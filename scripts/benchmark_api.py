"""Start an owned loopback server, verify real-artifact HTTP parity, and benchmark it."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time

import httpx
import numpy as np
from threadpoolctl import threadpool_limits

from triptime.download import sha256, write_json
from triptime.training import load_selected

ROOT = Path(__file__).resolve().parents[1]


def scenario(base_url, payload, endpoint, concurrency, requests, repetition):
    with httpx.Client(base_url=base_url, timeout=30, trust_env=False,
                      limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)) as client:
        for _ in range(10):
            client.post(endpoint, json=payload).raise_for_status()

        def issue(_):
            started = time.perf_counter()
            response = client.post(endpoint, json=payload)
            elapsed = (time.perf_counter() - started) * 1000
            return response.status_code, elapsed

        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            observations = list(pool.map(issue, range(requests)))
        duration = time.perf_counter() - started
    successes = [elapsed for status, elapsed in observations if status == 200]
    counts = {str(status): sum(value == status for value, _ in observations) for status, _ in observations}
    trips_per_request = len(payload["trips"]) if endpoint.endswith("batch") else 1
    return {"endpoint": endpoint, "concurrency": concurrency, "requests": requests,
            "trips_per_request": trips_per_request, "repetition": repetition,
            "status_counts": counts, "elapsed_seconds": duration,
            "successful_requests_per_second": len(successes) / duration,
            "successful_trips_per_second": len(successes) * trips_per_request / duration,
            "latency_ms": {f"p{q}": float(np.percentile(successes, q)) if successes else None for q in (50, 95, 99)}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/milestone-3")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    temporary = ROOT / "tmp/benchmarks"
    temporary.mkdir(parents=True, exist_ok=True)
    model, selection = load_selected(args.experiment)
    trips = json.loads((ROOT / "examples/trips.json").read_text(encoding="utf-8"))
    with threadpool_limits(limits=2):
        expected = model.predict(trips)
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "TRIPTIME_EXPERIMENT_DIR": str(args.experiment.resolve()), "MLFLOW_DISABLE_AGENT_HINT": "1"}
    server_command = [sys.executable, "-m", "uvicorn", "triptime.api:create_app", "--factory",
                      "--host", "127.0.0.1", "--port", str(port), "--workers", "1", "--no-access-log", "--log-level", "info"]
    log_path = temporary / "server.log"
    started = time.perf_counter()
    with log_path.open("w", encoding="utf-8") as log:
        server = subprocess.Popen(server_command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            deadline = time.monotonic() + 120
            with httpx.Client(base_url=base_url, timeout=3, trust_env=False) as client:
                while True:
                    if server.poll() is not None:
                        raise RuntimeError(f"Server exited; inspect {log_path}")
                    try:
                        ready = client.get("/ready")
                        if ready.status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if time.monotonic() >= deadline:
                        raise RuntimeError(f"Server not ready; inspect {log_path}")
                    time.sleep(.2)
                startup_seconds = time.perf_counter() - started
                metadata = client.get("/model").json()
                batch = client.post("/predict/batch", json={"trips": trips})
                batch.raise_for_status()
                np.testing.assert_allclose(batch.json()["duration_minutes"], expected, rtol=0, atol=1e-12)
                assert batch.json()["model_version"] == selection["selected_model_sha256"]
                singles = [client.post("/predict", json=trip).json()["duration_minutes"] for trip in trips]
                np.testing.assert_allclose(singles, expected, rtol=0, atol=1e-12)
                assert client.post("/predict", json={**trips[0], "pickup_zone": 264}).status_code == 422
                assert client.get("/health").status_code == 200
                write_json(args.output / "openapi.json", client.get("/openapi.json").json())
                write_json(args.output / "example-response.json", batch.json())
            results = []
            for endpoint, payload, concurrency, count in (
                ("/predict", trips[0], 1, 100),
                ("/predict", trips[0], 4, 200),
                ("/predict/batch", {"trips": trips * 16}, 1, 50),
            ):
                for repetition in range(1, 4):
                    result = scenario(base_url, payload, endpoint, concurrency, count, repetition)
                    results.append(result)
                    print(f"{endpoint}, concurrency={concurrency}, repeat={repetition}: p95={result['latency_ms']['p95']:.2f} ms", flush=True)
            if any(set(item["status_counts"]) != {"200"} for item in results):
                raise RuntimeError("Benchmark had failed requests; inspect output before claiming success")
            report = {
                "measured_at_utc": datetime.now(timezone.utc).isoformat(),
                "model_name": selection["selected_model"], "model_sha256": selection["selected_model_sha256"],
                "api_source_sha256": sha256(ROOT / "src/triptime/api.py"),
                "benchmark_source_sha256": sha256(Path(__file__)),
                "runtime": {"python": platform.python_version(), **{name: version(name) for name in ("fastapi", "uvicorn", "httpx", "scikit-learn")}},
                "machine": {"platform": platform.platform(), "processor": platform.processor(), "logical_cpus": os.cpu_count()},
                "configuration": {"server_workers": 1, "inference_workers": 1, "native_threads": 2,
                                  "max_pending_requests": 4, "warmup_requests_per_repetition": 10,
                                  "transport": "loopback HTTP/1.1, persistent connections, client/server on same machine"},
                "startup_to_ready_seconds": startup_seconds,
                "workload": "Repeated synthetic request examples from examples/trips.json; batch repeats both examples 16 times. No real production traffic.",
                "verification": {"http_matches_frozen_artifact": True, "single_matches_batch": True,
                                 "invalid_zone_returns_422": True, "health_returns_200": True},
                "results": results,
                "limitations": "Local warm-request measurements, not a capacity SLA. Client/server share a Windows workstation. Startup includes imports, model verification, warmup and polling. Ten warmups per repetition are excluded from throughput and latency. No TLS, cloud networking, sustained-load test, or cold-start distribution. Percentiles use successful requests only; status counts are included.",
            }
            write_json(args.output / "benchmark.json", report)
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
    print(f"Benchmark saved in {args.output}; owned server stopped")


if __name__ == "__main__":
    main()
