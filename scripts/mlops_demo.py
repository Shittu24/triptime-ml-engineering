"""One local candidate rejection, historical replay, artifact fault and rollback."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import duckdb
import httpx

from triptime.release_ops import (ROOT, SERVING_MODEL, FailureMonitor, build_release, commit_active,
                                 evaluate_candidate, read, require_eligible, runtime, sha,
                                 verify_outputs, verify_release, write_new)

REPORTS = ROOT / "reports/milestone-10"
RUN = ROOT / "artifacts/mlops/milestone10-v1"
EXPERIMENT = ROOT / "artifacts/experiments/213cefaae46efd68"
EVENTS = REPORTS / "events.jsonl"


def now():
    return datetime.now(timezone.utc).isoformat()


def event(kind, **details):
    value = {"event": kind, "at_utc": now(), **details}
    with EVENTS.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(value), flush=True)
    return value


def previous_evidence():
    manifests = {}
    for folder in ("reports/milestone-7", "reports/milestone-8", "reports/milestone-9", "reports/milestone-9/revision-1"):
        path = ROOT / folder
        verify_outputs(path, read(path / "manifest.json")["outputs"])
        manifests[folder + "/manifest.json"] = sha(path / "manifest.json")
    for folder in ("reports/milestone-9", "reports/milestone-9/revision-1"):
        verify_outputs(ROOT, read(ROOT / folder / "candidate.json")["provenance"]["files"])
    return manifests


class OwnedService:
    def __init__(self):
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            self.port = reserved.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = self.log = None
        self.stopped_pids = []

    def __enter__(self):
        return self

    def stop(self):
        if self.process is not None:
            process = self.process
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            self.stopped_pids.append(process.pid)
            self.process = None
        if self.log is not None:
            self.log.close()
            self.log = None

    def start(self, folder, phase):
        self.stop()
        self.log = (RUN / (phase + "-server.log")).open("x", encoding="utf-8")
        env = {**os.environ, "TRIPTIME_RELEASE_DIR": str(folder), "MLFLOW_DISABLE_AGENT_HINT": "1"}
        command = [str(ROOT / ".venv/Scripts/python.exe"), "-E", "-m", "uvicorn", "triptime.release_api:create_app",
                   "--factory", "--host", "127.0.0.1", "--port", str(self.port), "--workers", "1", "--no-access-log"]
        self.process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=self.log, stderr=subprocess.STDOUT,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.monotonic() + 120
        with httpx.Client(base_url=self.url, timeout=3, trust_env=False) as client:
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise RuntimeError("Demo service exited before liveness")
                try:
                    if client.get("/health").status_code == 200:
                        event("service_started", phase=phase, pid=self.process.pid)
                        return
                except httpx.TransportError:
                    pass
                time.sleep(.2)
        raise TimeoutError("Demo service startup timed out")

    def __exit__(self, *_):
        self.stop()


def check_service(client, manifest, examples, expected):
    ready = client.get("/ready")
    identity = client.get("/release")
    metadata = client.get("/model")
    ready.raise_for_status()
    identity.raise_for_status()
    metadata.raise_for_status()
    assert ready.json()["model_version"] == manifest["model_sha256"] == SERVING_MODEL
    assert identity.json()["release_id"] == manifest["release_id"] and identity.json()["ready"]
    assert identity.json()["max_pending"] == metadata.json()["max_pending_requests"] == manifest["max_pending"]
    values = []
    for request in examples:
        response = client.post("/predict", json=request)
        response.raise_for_status()
        output = response.json()
        assert output["model_name"] == manifest["model_name"] and output["model_version"] == SERVING_MODEL
        values.append(output["duration_minutes"])
    assert values == expected
    return {"passed": True, "release_id": manifest["release_id"], "model_sha256": SERVING_MODEL,
            "max_pending": manifest["max_pending"], "example_predictions": values, "ready_status": ready.status_code}


def healthy_replay(client, requests, expected, phase, manifest):
    outputs, elapsed = [], []
    for request in requests:
        started = time.perf_counter()
        response = client.post("/predict", json=request)
        elapsed.append((time.perf_counter() - started) * 1000)
        response.raise_for_status()
        value = response.json()
        assert value["model_version"] == manifest["model_sha256"] and value["model_name"] == manifest["model_name"]
        outputs.append(value["duration_minutes"])
    assert outputs == expected
    write_new(RUN / (phase + "-predictions.json"), outputs)
    return {"requests": len(requests), "successful": len(outputs), "failed": 0, "exact_prediction_parity": True,
            "max_absolute_difference_minutes": max(abs(a - b) for a, b in zip(outputs, expected)),
            "latency_min_ms": min(elapsed), "latency_max_ms": max(elapsed), "release_id": manifest["release_id"]}


def execute():
    plan = read(REPORTS / "plan.json")
    assert sha(ROOT / plan["plan"]) == plan["sha256"]
    assert not (REPORTS / "demo-start.json").exists(), "Preserve the recorded demonstration"
    preserved = previous_evidence()
    RUN.mkdir(parents=True, exist_ok=False)
    EVENTS.open("x", encoding="utf-8").close()
    code = {p.relative_to(ROOT).as_posix(): sha(p) for p in [Path(__file__), ROOT / "tests/test_release_ops.py",
            ROOT / "src/triptime/release_ops.py", ROOT / "src/triptime/release_api.py", ROOT / "docs/mlops-plan.md"]}
    write_new(REPORTS / "demo-start.json", {"at_utc": now(), "plan_sha256": sha(REPORTS / "plan.json"),
                                           "code": code, "runtime": runtime(), "previous_manifests": preserved})
    from triptime.training import load_selected
    from threadpoolctl import threadpool_limits
    model, selection = load_selected(EXPERIMENT)
    sample = ROOT / "data/runs/3880b0ad3a3891cc"
    assert sha(sample / "validation.parquet") == read(sample / "manifest.json")["outputs"]["validation.parquet"]
    with duckdb.connect() as connection:
        rows = connection.execute("SELECT pickup_zone, dropoff_zone, pickup_at FROM read_parquet(?) ORDER BY pickup_at, source_row LIMIT 10",
                                  [str(sample / "validation.parquet")]).fetchall()
    requests = [{"pickup_zone": int(a), "dropoff_zone": int(b), "pickup_at": t.isoformat()} for a, b, t in rows]
    assert len(requests) == plan["replay_rows"]
    with threadpool_limits(limits=2):
        expected = model.predict(requests).tolist()
    write_new(RUN / "historical-replay.json", {"requests": requests, "expected_predictions": expected})
    write_new(REPORTS / "replay-source.json", {"sample_sha256": sha(sample / "validation.parquet"), "month": "2024-02",
                                             "rows": len(rows), "selection": "pickup_at, source_row ascending; first 10 sampled rows",
                                             "local_replay_sha256": sha(RUN / "historical-replay.json"), "trip_rows_published": False})
    examples = read(ROOT / "examples/trips.json")
    example_values = read(ROOT / "reports/milestone-3/example-response.json")["duration_minutes"]
    with threadpool_limits(limits=2):
        assert model.predict(examples).tolist() == example_values
    releases = {}
    for label, pending in (("A", plan["release_a_max_pending"]), ("B", plan["release_b_max_pending"])):
        releases[label] = build_release(EXPERIMENT, RUN / "releases" / label, label, pending)
        verify_release(RUN / "releases" / label)
        write_new(REPORTS / f"release-{label}.json", releases[label])
        shutil.copytree(RUN / "releases" / label, RUN / "instances" / label)
    state = RUN / "active.json"
    phases, activations, checks = {}, [], {}
    with OwnedService() as service:
        service.start(RUN / "instances/A", "verify-A")
        with httpx.Client(base_url=service.url, timeout=5, trust_env=False) as client:
            checks["A"] = check_service(client, releases["A"], examples, example_values)
            activations.append(commit_active(state, releases["A"], checks["A"]))
            event("release_verified", label="A", release_id=releases["A"]["release_id"])
            # Reapply existing, already-observed policy; the neural artifact is never loaded for serving.
            before = sha(state)
            train = read(ROOT / "reports/milestone-7/train.json")
            candidate_path = "models/" + train["selected_config"] + "_seed42.pt"
            candidate = ROOT / "artifacts/neural/milestone7-v1" / candidate_path
            assert sha(candidate) == train["outputs"][candidate_path]
            decision = evaluate_candidate(read(ROOT / "reports/milestone-7/test.json"), read(ROOT / "reports/milestone-7/benchmark.json"), plan["latency_multiplier"])
            try:
                require_eligible(decision)
            except ValueError as error:
                rejection = {**decision, "candidate_sha256": sha(candidate), "reason": str(error),
                             "candidate_mlflow_run_id": read(ROOT / "reports/milestone-7/test.json")["results"]["neural"]["mlflow_run_id"],
                             "active_unchanged": sha(state) == before, "candidate_served": False}
            else:
                raise AssertionError("Expected the previously rejected neural candidate to fail unchanged gates")
            assert rejection["active_unchanged"]
            write_new(REPORTS / "rejection.json", rejection)
            event("candidate_rejected", gates=decision["gates"], active_unchanged=True)
            service.start(RUN / "instances/B", "verify-B")
            checks["B"] = check_service(client, releases["B"], examples, example_values)
            activations.append(commit_active(state, releases["B"], checks["B"]))
            event("release_verified", label="B", release_id=releases["B"]["release_id"])
            phases["healthy_B"] = healthy_replay(client, requests, expected, "healthy-B", releases["B"])
            service.stop()
            target = (RUN / "instances/B/experiment" / selection["selected_model"] / "model.joblib").resolve()
            assert target.is_relative_to((RUN / "instances/B").resolve())
            assert target != (EXPERIMENT / selection["selected_model"] / "model.joblib").resolve()
            original_hash = sha(target)
            with target.open("r+b") as stream:
                stream.seek(16)
                byte = stream.read(1)
                assert len(byte) == 1
                stream.seek(16)
                stream.write(bytes([byte[0] ^ 1]))
            assert sha(target) != original_hash
            fault = event("fault_injected", fault_type="disposable_model_copy_one_byte_corruption", original_sha256=original_hash, altered_sha256=sha(target))
            write_new(REPORTS / "fault.json", fault)
            service.start(RUN / "instances/B", "fault-B")
            monitor = FailureMonitor(plan["alert_consecutive_failures"])
            statuses = []
            alert = None
            for request in requests:
                response = client.post("/predict", json=request)
                ready = client.get("/ready")
                statuses.append(response.status_code)
                alert = monitor.observe(response.status_code, ready.status_code)
                if alert:
                    alert = event("alert", **{k: v for k, v in alert.items() if k != "event"}, release_id=releases["B"]["release_id"])
                    write_new(REPORTS / "alert.json", alert)
                    break
            assert alert and statuses == [503, 503] and client.get("/health").status_code == 200
            phases["fault_B"] = {"requests": len(statuses), "successful": 0, "failed": len(statuses),
                                 "prediction_statuses": statuses, "readiness_status": 503, "liveness_status": 200}
            recovery_started = time.perf_counter()
            service.stop()
            verify_release(RUN / "releases/A")
            shutil.copytree(RUN / "releases/A", RUN / "instances/rollback-A")
            service.start(RUN / "instances/rollback-A", "rollback-A")
            checks["rollback_A"] = check_service(client, releases["A"], examples, example_values)
            activations.append(commit_active(state, releases["A"], checks["rollback_A"]))
            phases["restored_A"] = healthy_replay(client, requests, expected, "restored-A", releases["A"])
            recovery_seconds = time.perf_counter() - recovery_started
            rollback = {"passed": True, "from_release": releases["B"]["release_id"], "to_release": releases["A"]["release_id"],
                        "recovery_seconds": recovery_seconds, "verification": checks["rollback_A"],
                        "replay_exact_match": True, "historical_requests_verified": len(requests), "active_state": read(state)}
            write_new(REPORTS / "rollback.json", rollback)
            event("rollback_verified", release_id=releases["A"]["release_id"], recovery_seconds=recovery_seconds)
    assert previous_evidence() == preserved
    verify_outputs(ROOT, code)
    for label in releases:
        verify_release(RUN / "releases" / label)
    assert sha(EXPERIMENT / selection["selected_model"] / "model.joblib") == SERVING_MODEL
    write_new(REPORTS / "compatibility.json", {"passed": True, "original_model_sha256": SERVING_MODEL,
                                             "example_predictions": example_values, "previous_manifests": preserved,
                                             "both_pristine_releases_unchanged": True, "original_candidate_and_assistant_sources_unchanged": True})
    write_new(REPORTS / "results.json", {"passed": True, "completed_at_utc": now(), "phases": phases, "service_checks": checks,
                                       "activations": activations, "rejected_candidates": 1, "faults": 1, "alerts": 1, "rollbacks": 1,
                                       "historical_replay_scenarios": 1, "owned_server_processes_stopped": len(service.stopped_pids),
                                       "all_owned_servers_stopped": service.process is None, "code": code})
    event("demo_complete", rejected_candidates=1, faults=1, alerts=1, rollbacks=1, owned_servers_stopped=len(service.stopped_pids))


if __name__ == "__main__":
    try:
        execute()
    except Exception as error:
        if (REPORTS / "demo-start.json").exists() and not (REPORTS / "results.json").exists():
            failure = REPORTS / "failure.json"
            if not failure.exists():
                write_new(failure, {"passed": False, "at_utc": now(), "error_type": type(error).__name__, "message": str(error)})
        raise
    sys.exit(0)
