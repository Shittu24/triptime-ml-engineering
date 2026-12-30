"""Release-policy boundaries; synthetic fixtures do not require trained assets."""

import copy

from fastapi.testclient import TestClient
import pytest

from triptime import release_api
from triptime.release_ops import FailureMonitor, commit_active, evaluate_candidate, read, require_eligible, sha, verify_outputs, write_new


def measurements():
    test = {"results": {n: {"overall": {"mae_minutes": mae, "p90_absolute_error_minutes": p90}}
                        for n, mae, p90 in [("neural", 4., 8.), ("hist_gradient_boosting_31", 5., 9.)]}}
    benchmark = {"results": [{"model": model, "batch_size": batch, "p95_ms": 10.}
                             for model in ("neural", "hist_gradient_boosting_31") for batch in (1, 32) for _ in range(3)]}
    return test, benchmark


@pytest.mark.parametrize("failure", ["mae_tie", "p90", "latency"])
def test_failed_gate_blocks_candidate(failure):
    test, benchmark = measurements()
    if failure == "mae_tie":
        test["results"]["neural"]["overall"]["mae_minutes"] = 5.
    elif failure == "p90":
        test["results"]["neural"]["overall"]["p90_absolute_error_minutes"] = 10.
    else:
        benchmark["results"][0]["p95_ms"] = 21.
    decision = evaluate_candidate(test, benchmark)
    assert not decision["eligible"]
    with pytest.raises(ValueError, match="activation forbidden"):
        require_eligible(decision)


def test_passing_gate_and_exact_latency_boundary():
    test, benchmark = measurements()
    benchmark["results"][0]["p95_ms"] = 20.
    require_eligible(evaluate_candidate(test, benchmark))


@pytest.mark.parametrize("failure", ["nan", "missing", "infinite_latency"])
def test_incomplete_or_nonfinite_measurements_fail_closed(failure):
    test, benchmark = measurements()
    if failure == "nan":
        test["results"]["neural"]["overall"]["mae_minutes"] = float("nan")
    elif failure == "missing":
        benchmark["results"].pop()
    else:
        benchmark["results"][0]["p95_ms"] = float("inf")
    with pytest.raises(ValueError):
        evaluate_candidate(test, benchmark)


def test_alert_requires_consecutive_failures_and_emits_only_once():
    monitor = FailureMonitor()
    assert monitor.observe(503, 503) is None
    assert monitor.observe(200, 200) is None
    assert monitor.observe(503, 200) is None
    assert monitor.observe(503, 503) is None
    assert monitor.observe(503, 503)["consecutive_failures"] == 2
    assert monitor.observe(503, 503) is None


def test_unverified_release_and_failed_candidate_leave_active_state_unchanged(tmp_path):
    state = tmp_path / "active.json"
    manifest = {"release_id": "A", "max_pending": 4}
    commit_active(state, manifest, {"release_id": "A", "passed": True})
    before = state.read_bytes()
    with pytest.raises(ValueError):
        commit_active(state, {**manifest, "release_id": "B"}, {"passed": True, "release_id": "A"})
    with pytest.raises(ValueError):
        require_eligible({"eligible": False, "gates": {"mae": False}})
    assert state.read_bytes() == before and read(state)["active"] == "A"


def test_integrity_check_rejects_changed_files_and_path_escape(tmp_path):
    p = tmp_path / "artifact.bin"
    p.write_bytes(b"original")
    outputs = {p.name: sha(p)}
    verify_outputs(tmp_path, outputs)
    p.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Artifact mismatch"):
        verify_outputs(tmp_path, outputs)
    with pytest.raises(ValueError, match="inside its root"):
        verify_outputs(tmp_path, {"../escape": "x"})


def test_corrupted_release_is_live_but_unready_without_loading_model(tmp_path, monkeypatch):
    write_new(tmp_path / "release.json", {"release_id": "fixture", "label": "B", "max_pending": 2})
    monkeypatch.setenv("TRIPTIME_RELEASE_DIR", str(tmp_path))
    def fail(_):
        raise ValueError("Artifact mismatch")
    monkeypatch.setattr(release_api, "verify_release", fail)
    monkeypatch.setattr(release_api, "default_loader", lambda _: pytest.fail("Unverified model must not load"))
    with TestClient(release_api.create_app()) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.get("/release").json()["ready"] is False
        assert client.post("/predict", json={"pickup_zone": 1, "dropoff_zone": 2, "pickup_at": "2024-02-01T00:00:00"}).status_code == 503


def test_release_evaluation_does_not_mutate_observed_evidence():
    test, benchmark = measurements()
    before = copy.deepcopy((test, benchmark))
    evaluate_candidate(test, benchmark)
    assert (test, benchmark) == before
