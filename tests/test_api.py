from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient
import numpy as np
import pytest

from triptime.api import create_app, MAX_BODY_BYTES

TRIP = {"pickup_zone": 161, "dropoff_zone": 236, "pickup_at": "2024-04-15T08:30:00"}
SELECTION = {"selected_model": "fixture", "selected_model_sha256": "a" * 64,
             "frozen_at_utc": "2026-12-17T00:00:00+00:00"}


class FixtureModel:
    def predict(self, rows):
        return np.asarray([row["pickup_zone"] / 10 for row in rows])


@pytest.fixture
def client():
    with TestClient(create_app(Path("fixture"), loader=lambda _: (FixtureModel(), SELECTION))) as session:
        yield session


def test_health_metadata_and_prediction_contract(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["model_version"] == "a" * 64
    assert client.get("/model").json()["max_batch_size"] == 100
    response = client.post("/predict", json=TRIP)
    assert response.status_code == 200
    assert response.json()["duration_minutes"] == 16.1
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    assert response.json()["model_version"] == "a" * 64
    assert client.get("/openapi.json").json()["paths"]["/predict"]["post"]["responses"]["503"]


def test_batch_order_matches_single_predictions(client):
    trips = [TRIP, {**TRIP, "pickup_zone": 132}]
    batch = client.post("/predict/batch", json={"trips": trips})
    assert batch.status_code == 200
    assert batch.json()["count"] == 2
    assert batch.json()["duration_minutes"] == [client.post("/predict", json=t).json()["duration_minutes"] for t in trips]


@pytest.mark.parametrize("change", [
    {"pickup_zone": 0}, {"pickup_zone": 264}, {"pickup_zone": True}, {"pickup_zone": "161"},
    {"dropoff_zone": 2.5}, {"dropoff_zone": None}, {"duration_minutes": 10},
    {"pickup_at": "2024-03-10T01:30:00"}, {"pickup_at": "2024-11-03T01:30:00"},
    {"pickup_at": "2024-04-15T08:30:00-04:00"}, {"pickup_at": "2024-04-15"},
    {"pickup_at": 1713169800}, {"pickup_at": "2006-01-01T00:00:00"},
    {"pickup_at": "2200-01-01T00:00:00"},
])
def test_bad_requests_are_rejected_without_echoing_input(client, change):
    response = client.post("/predict", json={**TRIP, **change})
    assert response.status_code == 422
    assert all("input" not in item and "ctx" not in item for item in response.json()["detail"])


def test_malformed_missing_and_atomic_batch_validation(client):
    assert client.post("/predict", content="{", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/predict", json={}).status_code == 422
    assert client.post("/predict/batch", json={"trips": []}).status_code == 422
    assert client.post("/predict/batch", json={"trips": [TRIP] * 101}).status_code == 422
    assert client.post("/predict/batch", json={"trips": [TRIP, {**TRIP, "pickup_zone": 0}]}).status_code == 422


@pytest.mark.parametrize("chunked", [False, True])
def test_oversized_body_is_rejected(client, chunked):
    payload = b" " * (MAX_BODY_BYTES + 1)
    response = client.post("/predict", content=iter([payload]) if chunked else payload, headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_missing_or_corrupt_artifact_stays_alive_but_unready():
    def broken_loader(_):
        raise ValueError("Checksum mismatch at private/internal/path")
    with TestClient(create_app(Path("missing"), loader=broken_loader)) as session:
        assert session.get("/health").status_code == 200
        for path in ("/ready", "/model"):
            response = session.get(path)
            assert response.status_code == 503
            assert "private" not in response.text
        assert session.post("/predict", json=TRIP).status_code == 503


def test_missing_configuration_is_unready(monkeypatch):
    monkeypatch.delenv("TRIPTIME_EXPERIMENT_DIR", raising=False)
    with TestClient(create_app()) as session:
        assert session.get("/ready").status_code == 503


def test_inference_failure_marks_model_unavailable():
    class BrokenAfterWarmup:
        calls = 0
        def predict(self, rows):
            self.calls += 1
            if self.calls == 1:
                return [10.0]
            return [float("nan")]
    with TestClient(create_app(Path("fixture"), loader=lambda _: (BrokenAfterWarmup(), SELECTION))) as session:
        assert session.post("/predict", json=TRIP).status_code == 500
        assert session.get("/ready").status_code == 503
        assert session.get("/health").status_code == 200


def test_bounded_capacity_preserves_health():
    entered, release = Event(), Event()
    class SlowAfterWarmup:
        calls = 0
        def predict(self, rows):
            self.calls += 1
            if self.calls > 1:
                entered.set()
                assert release.wait(5)
            return [10.0] * len(rows)
    with TestClient(create_app(Path("fixture"), loader=lambda _: (SlowAfterWarmup(), SELECTION), max_pending=1)) as session:
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(session.post, "/predict", json=TRIP)
            try:
                assert entered.wait(5)
                busy = session.post("/predict", json=TRIP)
                assert busy.status_code == 503
                assert busy.headers["Retry-After"] == "1"
                assert session.get("/health").status_code == 200
                assert session.get("/ready").status_code == 200
            finally:
                release.set()
            assert first.result(timeout=5).status_code == 200
