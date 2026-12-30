"""Verify completed experiment records and its selected MLflow checkpoint."""

from datetime import datetime, timezone
from pathlib import Path

from pytorch_experiment import EXPERIMENT, ROOT, read, tracking, verify, write
from triptime.download import sha256


def main():
    stages = {name: verify(EXPERIMENT, name) for name in
              ("prepare-train", "pilot", "train", "test", "benchmark")}
    selection = stages["train"]
    access = read(EXPERIMENT / "test-access.json")
    assert access["selection_sha256"] == sha256(EXPERIMENT / "train.json")
    assert datetime.fromisoformat(selection["recorded_at_utc"]) < datetime.fromisoformat(access["access_started_at_utc"])
    validation = read(EXPERIMENT / "validation.json")
    assert len(validation) == 10
    assert all(v["training"]["eligible"] for v in validation.values() if "training" in v)
    client, experiment_id = tracking()
    runs = []
    for phase, results in (("validation", validation), ("final_test", stages["test"]["results"])):
        for name, result in results.items():
            run = client.get_run(result["mlflow_run_id"])
            assert run.info.status == "FINISHED" and run.info.experiment_id == experiment_id
            assert run.data.tags["phase"] == phase
            assert run.data.metrics[phase + "_mae_minutes"] == result["overall"]["mae_minutes"]
            if "training" in result:
                history = client.get_metric_history(run.info.run_id, "validation_mae")
                assert len(history) == len(result["training"]["history"])
                assert [(m.step, m.value) for m in sorted(history, key=lambda m: m.step)] == [
                    (r["epoch"], r["validation_mae"]) for r in result["training"]["history"]]
            runs.append({"name": name, "phase": phase, "run_id": run.info.run_id, "status": run.info.status})
    assert len(client.search_runs([experiment_id])) == len(runs) == 13
    selected_name = selection["selected_config"] + "_seed42"
    destination = ROOT / "artifacts/neural/verification"
    destination.mkdir(exist_ok=True)
    downloaded = Path(client.download_artifacts(validation[selected_name]["mlflow_run_id"], selected_name + ".pt", str(destination)))
    checkpoint_sha = sha256(EXPERIMENT / "models" / (selected_name + ".pt"))
    assert sha256(downloaded) == checkpoint_sha
    original = read(ROOT / "reports/milestone-7/original-service-check.json")
    assert original["unchanged"]
    assert sha256(ROOT / "artifacts/experiments/213cefaae46efd68/hist_gradient_boosting_31/model.joblib") == original["model_sha256"]
    inventory = read(ROOT / "reports/milestone-7/planning-inventory.json")
    for name, digest in inventory["protected_source_sha256"].items():
        assert sha256(ROOT / "src/triptime" / name) == digest
    result = {"passed": True, "verified_at_utc": datetime.now(timezone.utc).isoformat(),
              "verified_stage_sha256": {n: sha256(EXPERIMENT / (n + ".json")) for n in stages},
              "mlflow_runs": runs, "selected_mlflow_checkpoint_sha256": checkpoint_sha,
              "original_service_check": original, "protected_source_unchanged": True,
              "selection_precedes_holdout_access": True}
    write(ROOT / "reports/milestone-7/verification.json", result)
    print("Verified five sealed stages, 13 MLflow runs, selected checkpoint and original service artifact.")


if __name__ == "__main__":
    main()
