"""Optional experiment tests; core serving CI does not install PyTorch."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch")
from triptime.neural import CONFIGS, NeuralPredictor, ZoneVocabulary, fit_neural


@pytest.fixture
def trips():
    return pd.DataFrame({"pickup_zone": [1, 2, 1, 2] * 8, "dropoff_zone": [3, 4, 4, 3] * 8,
                         "pickup_at": ["2024-04-15T08:00:00"] * 32,
                         "duration_minutes": [10., 20., 12., 18.] * 8})


def test_vocabulary_is_training_only_and_time_contract(trips):
    vocabulary = ZoneVocabulary.fit(trips)
    request = pd.DataFrame([{"pickup_zone": 263, "dropoff_zone": 3, "pickup_at": "2024-05-19T23:00:00"}])
    zones, times = vocabulary.transform(request)
    assert zones.tolist() == [[0, 1]]
    assert times.tolist() == [[1., 1.]]
    assert vocabulary.zones == [[1, 2], [3, 4]]
    for invalid in (0, 264, True, 1.5):
        with pytest.raises(ValueError):
            vocabulary.transform(request.assign(pickup_zone=invalid))


def test_determinism_reload_batch_parity_and_unknown(trips, tmp_path):
    validation = trips.assign(pickup_zone=263, pickup_at="2024-05-15T08:00:00")
    first, report = fit_neural(trips, validation, CONFIGS["mlp_small_regularized"], 42, epochs=3)
    second, repeated = fit_neural(trips, validation, CONFIGS["mlp_small_regularized"], 42, epochs=3)
    assert report["eligible"] and report["history"] == repeated["history"]
    assert 263 not in first.vocabulary.zones[0]
    predictions = first.predict(validation)
    np.testing.assert_allclose(predictions, second.predict(validation), atol=1e-5, rtol=0)
    np.testing.assert_allclose(predictions, [first.predict(validation.iloc[[i]])[0]
                                           for i in range(len(validation))], atol=1e-5, rtol=0)
    assert np.isfinite(predictions).all() and (predictions > 0).all()
    assert first.model.pickup.weight[0].detach().numpy().tolist() == [0.] * 8
    path = tmp_path / "model.pt"
    first.save(path)
    np.testing.assert_allclose(predictions, NeuralPredictor.load(path).predict(validation), atol=1e-5, rtol=0)


def test_timeout_is_ineligible_and_pilot_has_no_validation(trips):
    _, report = fit_neural(trips, None, CONFIGS["mlp_small"], 42, epochs=2, seconds=0)
    assert not report["eligible"]
    _, report = fit_neural(trips, None, CONFIGS["mlp_small"], 42, epochs=2)
    assert report["eligible"] and len(report["history"]) == 2
    assert all("validation_mae" not in row for row in report["history"])


def test_final_test_requires_sealed_selection_before_download(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "scripts/pytorch_experiment.py"
    spec = importlib.util.spec_from_file_location("pytorch_experiment", path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    def forbidden(*args, **kwargs):
        pytest.fail("Final-test source accessed before selection verified")
    monkeypatch.setattr(driver, "download", forbidden)
    with pytest.raises(FileNotFoundError):
        driver.final_test(tmp_path)


def test_seal_rejects_changed_artifact(tmp_path):
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "scripts/pytorch_experiment.py"
    spec = importlib.util.spec_from_file_location("pytorch_experiment", path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    artifact = tmp_path / "model.pt"
    artifact.write_bytes(b"original")
    driver.seal(tmp_path, "train", {}, [artifact])
    assert driver.verify(tmp_path, "train")["outputs"]
    artifact.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        driver.verify(tmp_path, "train")


def test_staged_search_and_holdout_on_synthetic_data(trips, tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path
    import duckdb
    path = Path(__file__).resolve().parents[1] / "scripts/pytorch_experiment.py"
    spec = importlib.util.spec_from_file_location("pytorch_experiment", path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    monkeypatch.setattr(driver, "provenance", lambda: {"synthetic": True})
    monkeypatch.setattr(driver, "tracking", lambda: (None, "fixture"))
    monkeypatch.setattr(driver, "log_result", lambda *a, **k: "synthetic-test-run")
    accessed = []
    def fixture_sample(root, month, split):
        accessed.append(month)
        if month == "2024-06":
            assert (root / "train.json").exists()
        frame = trips.assign(source_row=np.arange(len(trips)), pickup_at=month + "-15T08:00:00")
        with duckdb.connect() as connection:
            connection.register("fixture", frame)
            connection.execute("COPY fixture TO ? (FORMAT PARQUET)", [str(root / (split + ".parquet"))])
        return {"month": month, "synthetic": True}
    monkeypatch.setattr(driver, "sample", fixture_sample)
    driver.prepare_training(tmp_path)
    driver.seal(tmp_path, "pilot", {"epochs": 2, "seconds_per_run": 60, "search_seconds": 600})
    selection = driver.train(tmp_path)
    assert selection["selected_seed"] == 42
    assert len(driver.read(tmp_path / "validation.json")) == 10
    assert accessed == ["2024-04", "2024-05"]
    result = driver.final_test(tmp_path)
    assert accessed == ["2024-04", "2024-05", "2024-06"]
    assert set(result["results"]) == {"global_median", "hist_gradient_boosting_31", "neural"}
    assert result["holdout_now_observed"]
