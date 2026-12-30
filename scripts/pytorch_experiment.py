"""Bounded, staged CPU experiment. June is inaccessible until selection is sealed."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import logging
from pathlib import Path
import platform
import shutil
import time

import duckdb
import joblib
from mlflow import MlflowClient
import numpy as np
from threadpoolctl import threadpool_limits

from triptime.data import prepare
from triptime.download import download, sha256
from triptime.evaluation import evaluate_predictions, metrics, read_sample
from triptime.features import INPUT_COLUMNS
from triptime.models import candidates
from triptime.neural import CONFIGS, NeuralPredictor, deterministic, fit_neural
from triptime.pipeline import SOURCE_BASE, workspace_lock

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "artifacts/neural/milestone7-v1"
PLAN = ROOT / "docs/pytorch-experiment-plan.md"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def provenance():
    paths = [PLAN, Path(__file__), ROOT / "requirements-pytorch.lock"]
    paths += [ROOT / "src/triptime" / name for name in
              ("neural.py", "features.py", "models.py", "data.py", "evaluation.py", "download.py")]
    return {"files": {p.relative_to(ROOT).as_posix(): sha256(p) for p in paths},
            "versions": {"python": platform.python_version(), **{n: version(n) for n in
                         ("torch", "numpy", "pandas", "scikit-learn", "mlflow", "duckdb", "joblib")}}}


def seal(root, stage, payload, files=()):
    value = {**payload, "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
             "provenance": provenance(), "outputs": {p.relative_to(root).as_posix(): sha256(p) for p in files}}
    write(root / (stage + ".json"), value)
    return value


def verify(root, stage):
    value = read(root / (stage + ".json"))
    if value["provenance"] != provenance():
        raise ValueError("Code, plan or runtime changed since " + stage + "; preserve this experiment")
    for name, digest in value["outputs"].items():
        if sha256(root / name) != digest:
            raise ValueError("Checksum mismatch: " + name)
    return value


def sample(root, month, split):
    source = ROOT / "data/raw" / f"yellow_tripdata_{month}.parquet"
    receipt = download(f"{SOURCE_BASE}/{source.name}", source)
    path = root / (split + ".parquet")
    if path.exists():
        raise ValueError("Unsealed sample exists; preserve and investigate: " + str(path))
    with duckdb.connect() as connection:
        connection.execute("SET threads=2")
        connection.execute("SET memory_limit='1GB'")
        summary = prepare(connection, source, month, path, 100000, 42)
    return {"source": receipt, "split": summary}


def prepare_training(root):
    summary = sample(root, "2024-04", "train")
    return seal(root, "prepare-train", summary, [root / "train.parquet"])


def pilot(root):
    verify(root, "prepare-train")
    training = read_sample(root / "train.parquet").iloc[:10000]
    _, result = fit_neural(training, None, CONFIGS["mlp_medium_regularized"], 42, epochs=2, seconds=1800)
    if not result["eligible"]:
        raise ValueError("Training-only pilot failed runtime limit")
    # Conservative 2x margin on the 10x row-count scaling estimate.
    estimated_epoch_seconds = result["elapsed_seconds"] / 2 * 10 * 2
    epochs = min(50, int(1500 / max(estimated_epoch_seconds, .001)))
    if epochs < 2:
        raise ValueError("Pilot suggests budget is infeasible; stop before validation access")
    return seal(root, "pilot", {"training_only": True, "pilot": result, "epochs": epochs,
                                "seconds_per_run": 1800, "search_seconds": 14400,
                                "estimated_epoch_seconds_with_margin": estimated_epoch_seconds},
                [root / "prepare-train.json"])


def report(training, frame, predictions):
    result = evaluate_predictions(training, frame, predictions)
    unknown = (~frame.pickup_zone.isin(training.pickup_zone.unique())
               | ~frame.dropoff_zone.isin(training.dropoff_zone.unique())).to_numpy()
    result["by_individual_zone_coverage"] = [
        {"group": name, **metrics(frame.duration_minutes.to_numpy()[mask], predictions[mask])}
        for name, mask in (("known_zones", ~unknown), ("at_least_one_unseen_zone", unknown)) if mask.any()]
    return result


def tracking():
    folder = ROOT / "artifacts/neural/tracking"
    folder.mkdir(parents=True, exist_ok=True)
    client = MlflowClient(tracking_uri="sqlite:///" + (folder / "mlflow.db").as_posix())
    experiment = client.get_experiment_by_name("TripTime-PyTorch-April-June")
    identifier = experiment.experiment_id if experiment else client.create_experiment(
        "TripTime-PyTorch-April-June", artifact_location=(folder / "artifacts").as_uri())
    return client, identifier


def log_result(client, experiment_id, name, phase, value, artifact_paths, params):
    run = client.create_run(experiment_id, tags={"mlflow.runName": name, "phase": phase,
                            "plan_sha256": sha256(PLAN)})
    identifier = run.info.run_id
    try:
        for key, val in params.items():
            client.log_param(identifier, key, json.dumps(val))
        if "overall" in value:
            for key, val in value["overall"].items():
                client.log_metric(identifier, phase + "_" + key, val)
        for row in value.get("training", {}).get("history", []):
            for key in ("train_mae", "validation_mae"):
                client.log_metric(identifier, key, row[key], step=row["epoch"])
        for path in artifact_paths:
            client.log_artifact(identifier, str(path))
        client.set_terminated(identifier, "FINISHED")
    except Exception:
        client.set_terminated(identifier, "FAILED")
        raise
    return identifier


def train(root):
    verify(root, "prepare-train")
    limits = verify(root, "pilot")
    if (root / "validation.parquet").exists() or (root / "models").exists():
        raise ValueError("Partial search exists; no silent rerun or extra search permitted")
    validation_meta = sample(root, "2024-05", "validation")
    training, validation = read_sample(root / "train.parquet"), read_sample(root / "validation.parquet")
    models = root / "models"
    models.mkdir()
    client, experiment_id = tracking()
    results, files = {}, [root / "validation.parquet", root / "train.parquet", root / "pilot.json"]
    parameters = {"provenance": provenance(), "train_sha256": sha256(root / "train.parquet"),
                  "validation_sha256": sha256(root / "validation.parquet"), "limits": limits}
    write(root / "search-start.json", {"started_at_utc": datetime.now(timezone.utc).isoformat(), **parameters})
    files.append(root / "search-start.json")
    for name in ("global_median", "hist_gradient_boosting_31"):
        model = candidates(42)[name]
        start = time.monotonic()
        model.fit(training.loc[:, list(INPUT_COLUMNS)], training.duration_minutes)
        results[name] = report(training, validation, model.predict(validation.loc[:, list(INPUT_COLUMNS)]))
        results[name]["fit_seconds"] = time.monotonic() - start
        path = models / (name + ".joblib")
        joblib.dump(model, path)
        np.testing.assert_allclose(model.predict(validation.iloc[:32]), joblib.load(path).predict(validation.iloc[:32]), atol=1e-5, rtol=0)
        files.append(path)
        metric_path = root / (name + ".json")
        write(metric_path, results[name])
        results[name]["mlflow_run_id"] = log_result(client, experiment_id, name, "validation", results[name],
                                                   [path, metric_path, PLAN, root / "search-start.json"], parameters)
        files.append(metric_path)
        print(name, results[name]["overall"], flush=True)
    started = time.monotonic()
    for name, config in CONFIGS.items():
        for seed in (42, 43):
            if time.monotonic() - started >= limits["search_seconds"]:
                raise ValueError("Search budget exhausted")
            identifier = f"{name}_seed{seed}"
            model, fitted = fit_neural(training, validation, config, seed,
                                       epochs=limits["epochs"], seconds=limits["seconds_per_run"])
            result = {"training": fitted}
            if fitted["eligible"]:
                result.update(report(training, validation, model.predict(validation)))
                path = models / (identifier + ".pt")
                model.save(path)
                np.testing.assert_allclose(model.predict(validation.iloc[:32]),
                                           NeuralPredictor.load(path).predict(validation.iloc[:32]), atol=1e-5, rtol=0)
                files.append(path)
            metric_path = root / (identifier + ".json")
            write(metric_path, result)
            files.append(metric_path)
            result["mlflow_run_id"] = log_result(client, experiment_id, identifier, "validation", result,
                                                  [metric_path, PLAN, root / "search-start.json"] + ([path] if fitted["eligible"] else []),
                                                  {**parameters, "seed": seed, "config": config})
            results[identifier] = result
            print(identifier, result.get("overall", {"eligible": False}), flush=True)
    ranked = []
    for name in CONFIGS:
        runs = [results[f"{name}_seed{seed}"] for seed in (42, 43)]
        if all(run["training"]["eligible"] for run in runs):
            ranked.append((float(np.mean([r["overall"]["mae_minutes"] for r in runs])), runs[0]["training"]["parameters"], name))
    if not ranked:
        raise ValueError("No eligible neural configuration")
    winner = min(ranked)[2]
    write(root / "validation.json", results)
    files.append(root / "validation.json")
    selection = {"selected_config": winner, "selected_seed": 42, "ranking": sorted(ranked),
                 "validation_metadata": validation_meta, "training_refit_on_validation": False,
                 "final_test_month": "2024-06", "test_access": "not yet accessed by this experiment"}
    return seal(root, "train", selection, files)


def selected_models(root, selection):
    return {"global_median": joblib.load(root / "models/global_median.joblib"),
            "hist_gradient_boosting_31": joblib.load(root / "models/hist_gradient_boosting_31.joblib"),
            "neural": NeuralPredictor.load(root / "models" / (selection["selected_config"] + "_seed42.pt"))}


def final_test(root):
    # Verification intentionally precedes all June paths, source reads and downloads.
    selection = verify(root, "train")
    verify(root, "prepare-train")
    models = selected_models(root, selection)
    write(root / "test-access.json", {"selection_sha256": sha256(root / "train.json"),
                                      "access_started_at_utc": datetime.now(timezone.utc).isoformat()})
    summary = sample(root, "2024-06", "test")
    training, sample_frame = read_sample(root / "train.parquet"), read_sample(root / "test.parquet")
    client, experiment_id = tracking()
    results = {}
    for name, model in models.items():
        result = report(training, sample_frame, model.predict(sample_frame.loc[:, list(INPUT_COLUMNS)]))
        path = root / ("test-" + name + ".json")
        write(path, result)
        result["mlflow_run_id"] = log_result(client, experiment_id, name, "final_test", result,
                                             [path, root / "train.json"], {"selection_sha256": sha256(root / "train.json")})
        results[name] = result
        print("June", name, result["overall"], flush=True)
    return seal(root, "test", {"results": results, "metadata": summary,
                               "selection_sha256": sha256(root / "train.json"), "holdout_now_observed": True},
                [root / "test.parquet", root / "test-access.json", root / "train.json"])


def benchmark(root):
    selection, test = verify(root, "train"), verify(root, "test")
    verify(root, "prepare-train")
    models = selected_models(root, selection)
    # Fixed training examples; benchmark does not perform new holdout evaluation.
    requests = read_sample(root / "train.parquet").iloc[:32].loc[:, list(INPUT_COLUMNS)]
    outputs = []
    for name, model in models.items():
        batch = model.predict(requests)
        np.testing.assert_allclose(batch, [model.predict(requests.iloc[[i]])[0] for i in range(32)], atol=1e-5, rtol=0)
        for size in (1, 32):
            for repetition in range(3):
                frame = requests.iloc[:size]
                for _ in range(10):
                    model.predict(frame)
                durations = []
                for _ in range(100):
                    start = time.perf_counter()
                    model.predict(frame)
                    durations.append((time.perf_counter() - start) * 1000)
                outputs.append({"model": name, "batch_size": size, "repetition": repetition,
                                "p50_ms": float(np.quantile(durations, .5)), "p95_ms": float(np.quantile(durations, .95))})
    worst = lambda name, size: max(r["p95_ms"] for r in outputs if r["model"] == name and r["batch_size"] == size)
    neural = test["results"]["neural"]["overall"]
    boosting = test["results"]["hist_gradient_boosting_31"]["overall"]
    gates = {"mae_improves": neural["mae_minutes"] < boosting["mae_minutes"],
             "p90_no_worse": neural["p90_absolute_error_minutes"] <= boosting["p90_absolute_error_minutes"],
             "latency_within_2x": all(worst("neural", size) <= 2 * worst("hist_gradient_boosting_31", size) for size in (1, 32))}
    return seal(root, "benchmark", {"results": outputs, "gates": gates,
                                    "numerical_gate_pass": all(gates.values()),
                                    "serving_default_changed": False, "batch_single_parity": True,
                                    "machine": {"platform": platform.platform(), "processor": platform.processor(), "threads": 2},
                                    "artifact_bytes": {p.name: p.stat().st_size for p in (root / "models").iterdir()}},
                [root / "test.json", root / "train.json"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare-train", "pilot", "train", "test", "benchmark", "snapshot"])
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    deterministic(42)
    EXPERIMENT.mkdir(parents=True, exist_ok=True)
    with workspace_lock(EXPERIMENT), threadpool_limits(limits=2):
        if args.stage == "snapshot":
            output = ROOT / "reports/milestone-7"
            output.mkdir(exist_ok=True)
            for stage in ("prepare-train", "pilot", "train", "test", "benchmark"):
                verify(EXPERIMENT, stage)
            for path in EXPERIMENT.glob("*.json"):
                shutil.copy2(path, output / path.name)
            return
        path = EXPERIMENT / (args.stage + ".json")
        if path.exists():
            verify(EXPERIMENT, args.stage)
            print("Reused verified stage:", args.stage)
            return
        actions = {"prepare-train": prepare_training, "pilot": pilot, "train": train,
                   "test": final_test, "benchmark": benchmark}
        result = actions[args.stage](EXPERIMENT)
        print("Completed:", args.stage, "at", result["recorded_at_utc"])


if __name__ == "__main__":
    main()
