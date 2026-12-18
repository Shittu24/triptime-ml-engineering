from dataclasses import asdict
from types import SimpleNamespace
import shutil

import numpy as np
import pytest

from triptime import training as module
from triptime.data import prepare
from triptime.download import sha256, write_json
from triptime.pipeline import Config


class RecordingTracker:
    def __init__(self):
        self.runs = []
        self.metrics = []

    def create_run(self, experiment_id, tags):
        self.runs.append(tags)
        return SimpleNamespace(info=SimpleNamespace(run_id=str(len(self.runs))))

    def log_metric(self, run_id, key, value):
        self.metrics.append((run_id, key, value))

    def log_param(self, *args, **kwargs):
        pass

    def log_artifacts(self, *args, **kwargs):
        pass

    def log_artifact(self, *args, **kwargs):
        pass

    def set_terminated(self, *args, **kwargs):
        pass

    def set_tag(self, *args, **kwargs):
        pass


@pytest.fixture
def experiment(monkeypatch, connection, source_factory, tmp_path):
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    for split, month, duration in (("train", "01", 10), ("validation", "02", 20)):
        source = source_factory([(f"2024-{month}-02 12:00:00", f"2024-{month}-02 12:{duration}:00", 1, 2, 1, 1)], f"{split}.parquet")
        prepare(connection, source, f"2024-{month}", dataset / f"{split}.parquet", 10, 42)
    write_json(dataset / "manifest.json", {"run_id": "synthetic", "provenance": {"config": asdict(Config(sample_size=10))},
               "outputs": {name: sha256(dataset / name) for name in ("train.parquet", "validation.parquet")}})
    tracker = RecordingTracker()
    monkeypatch.setattr(module, "tracker", lambda root: (tracker, "1"))
    original_candidates = module.candidates
    monkeypatch.setattr(module, "candidates", lambda seed: {k: v for k, v in original_candidates(seed).items() if k in ("global_median", "route_time_median")})
    target = module.train(dataset, tmp_path / "models", tmp_path / "tracking")
    return target, dataset, tracker


def test_training_reuse_and_artifact_predictions(experiment, tmp_path):
    target, dataset, tracker = experiment
    assert module.train(dataset, tmp_path / "models", tmp_path / "tracking") == target
    assert len(tracker.runs) == 2
    model, selection = module.load_selected(target)
    assert selection["selected_model"] == "global_median"
    np.testing.assert_array_equal(model.predict([{"pickup_zone": 5, "dropoff_zone": 6, "pickup_at": "2024-04-01"}]), [10])


def test_holdout_follows_frozen_selection_and_is_reused(experiment, source_factory, monkeypatch, tmp_path):
    target, dataset, tracker = experiment
    source = source_factory([("2024-03-02 12:00:00", "2024-03-02 12:30:00", 1, 2, 1, 1)], "march.parquet")
    calls = []
    def fetch(url, destination):
        assert (target / "selection.json").exists()
        assert "2024-03" in url
        calls.append(url)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return {"url": url, "sha256": sha256(destination), "bytes": destination.stat().st_size}
    monkeypatch.setattr(module, "download", fetch)
    result = module.test_frozen(target, dataset, tmp_path / "data", tmp_path / "tracking")
    report = module.read_json(result / "test.json")
    assert report["selected"]["overall"]["mae_minutes"] == 20
    assert report["frozen_at_utc"] <= report["evaluated_at_utc"]
    assert module.test_frozen(target, dataset, tmp_path / "data", tmp_path / "tracking") == result
    assert len(calls) == 1
    assert tracker.runs[-1]["phase"] == "final_test"


def test_corruption_blocks_holdout_before_download(experiment, monkeypatch, tmp_path):
    target, dataset, _ = experiment
    (target / "global_median/model.joblib").write_bytes(b"corrupted")
    monkeypatch.setattr(module, "download", lambda *args: pytest.fail("Holdout read before artifact validation"))
    with pytest.raises(ValueError, match="checksum mismatch"):
        module.test_frozen(target, dataset, tmp_path / "data", tmp_path / "tracking")
