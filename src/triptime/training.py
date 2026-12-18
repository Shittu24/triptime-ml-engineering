"""Tracked validation experiments, frozen selection, and separate holdout evaluation."""

from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import logging
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time

import duckdb
import joblib
from mlflow import MlflowClient
import numpy as np
from threadpoolctl import threadpool_limits

from triptime.data import month_bounds, prepare
from triptime.download import download, sha256, write_json
from triptime.evaluation import choose_winner, evaluate_predictions, read_sample
from triptime.features import INPUT_COLUMNS
from triptime.models import candidates
from triptime.pipeline import SOURCE_BASE, code_fingerprint, workspace_lock

LOGGER = logging.getLogger(__name__)
PROJECT = Path(__file__).resolve().parents[2]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def versions():
    return {"python": platform.python_version(), **{name: version(name) for name in
            ("duckdb", "scikit-learn", "pandas", "numpy", "mlflow", "joblib", "threadpoolctl")}}


def prediction_code_fingerprint():
    digest = hashlib.sha256()
    for name in ("data.py", "features.py", "models.py"):
        digest.update(name.encode())
        digest.update((Path(__file__).parent / name).read_bytes())
    return digest.hexdigest()


def revision():
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT, capture_output=True, text=True)
    except FileNotFoundError:
        return "uncommitted-local-workspace"
    return result.stdout.strip() if result.returncode == 0 else "uncommitted-local-workspace"


def verify_outputs(directory, manifest):
    for name, expected in manifest["outputs"].items():
        if sha256(directory / name) != expected:
            raise ValueError(f"Artifact checksum mismatch: {name}")


def output_hashes(directory):
    return {path.relative_to(directory).as_posix(): sha256(path)
            for path in sorted(directory.rglob("*")) if path.is_file() and path.name != "experiment.json"}


def tracker(root):
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    uri = "sqlite:///" + (root / "mlflow.db").as_posix()
    client = MlflowClient(tracking_uri=uri)
    name = "TripTime-duration"
    experiment = client.get_experiment_by_name(name)
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(
        name, artifact_location=(root / "artifacts").as_uri())
    return client, experiment_id


def comparison_markdown(results, winner):
    lines = ["# Milestone 2: validation comparison", "", f"Selected by February MAE: **{winner}**.", "",
             "All candidates were fitted on January only. No March data was used for selection.", "",
             "| Candidate | MAE (min) | Median AE | P90 AE |", "|---|---:|---:|---:|"]
    for name, report in results.items():
        m = report["overall"]
        lines.append(f"| {name} | {m['mae_minutes']:.3f} | {m['median_absolute_error_minutes']:.3f} | {m['p90_absolute_error_minutes']:.3f} |")
    lines += ["", "## Route slices", "", "| Candidate | Route frequency in January sample | Rows | MAE (min) |", "|---|---|---:|---:|"]
    for name, report in results.items():
        for row in report["by_training_route_frequency"]:
            lines.append(f"| {name} | {row['route_frequency']} | {row['rows']:,} | {row['mae_minutes']:.3f} |")
    lines += ["", "Detailed hourly metrics, fallback usage, model parameters, and MLflow run IDs are in validation.json and selection.json. Training times are local execution measurements, not serving latency benchmarks.", "",
              "These results cover accepted 1-120 minute trips and known zone IDs; excluded trips and DST transition dates are outside the measured scope.", ""]
    return "\n".join(lines)


def train(dataset_dir, artifact_root, tracking_root):
    dataset_dir, artifact_root = Path(dataset_dir).resolve(), Path(artifact_root).resolve()
    data_manifest = read_json(dataset_dir / "manifest.json")
    verify_outputs(dataset_dir, data_manifest)
    configuration = data_manifest["provenance"]["config"]
    if (configuration["train_month"], configuration["validation_month"]) != ("2024-01", "2024-02"):
        raise ValueError("Milestone 2 requires the fixed January/February 2024 experiment")
    model_set = candidates(configuration["seed"])
    provenance = {
        "data_manifest_sha256": sha256(dataset_dir / "manifest.json"),
        "data_run_id": data_manifest["run_id"], "code_sha256": code_fingerprint(),
        "prediction_code_sha256": prediction_code_fingerprint(),
        "versions": versions(), "git_revision": revision(),
        "plan_sha256": sha256(PROJECT / "docs/model-plan.md"),
        "selection_rule": "minimum February MAE, then lexicographic candidate name",
        "training_policy": "January only; no refit after selection", "seed": configuration["seed"],
        "candidate_names": list(model_set),
    }
    identifier = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
    with workspace_lock(artifact_root):
        target = artifact_root / identifier
        if target.exists():
            manifest = read_json(target / "experiment.json")
            if manifest["provenance"] != provenance:
                raise ValueError("Experiment provenance mismatch")
            verify_outputs(target, manifest)
            LOGGER.info("Reusing verified experiment %s", identifier)
            return target
        training, validation = read_sample(dataset_dir / "train.parquet"), read_sample(dataset_dir / "validation.parquet")
        X, y = training.loc[:, list(INPUT_COLUMNS)], training["duration_minutes"]
        validation_X = validation.loc[:, list(INPUT_COLUMNS)]
        client, experiment_id = tracker(Path(tracking_root))
        with tempfile.TemporaryDirectory(prefix=".training-", dir=artifact_root) as temporary:
            staging = Path(temporary) / "experiment"
            staging.mkdir()
            shutil.copy2(dataset_dir / "manifest.json", staging / "data-manifest.json")
            shutil.copy2(PROJECT / "docs/model-plan.md", staging / "model-plan.md")
            source_dir = staging / "source" / "triptime"
            source_dir.mkdir(parents=True)
            for source in Path(__file__).parent.glob("*.py"):
                shutil.copy2(source, source_dir / source.name)
            for name in ("pyproject.toml", "requirements-ml.lock"):
                shutil.copy2(PROJECT / name, staging / name)
            results, runs, model_hashes = {}, {}, {}
            for name, model in model_set.items():
                LOGGER.info("Training %s", name)
                run = client.create_run(experiment_id, tags={"mlflow.runName": name,
                    "experiment_fingerprint": identifier, "code_sha256": provenance["code_sha256"],
                    "data_run_id": data_manifest["run_id"], "git_revision": provenance["git_revision"],
                    "phase": "validation"})
                run_id = run.info.run_id
                runs[name] = run_id
                try:
                    params = {key: str(value) for key, value in model.get_params(deep=True).items()
                              if value is None or isinstance(value, (str, int, float, bool))}
                    for key, value in params.items():
                        client.log_param(run_id, key, value)
                    client.log_param(run_id, "training_rows", len(training))
                    client.log_param(run_id, "validation_rows", len(validation))
                    started = time.perf_counter()
                    with threadpool_limits(limits=2):
                        model.fit(X, y)
                        predictions = model.predict(validation_X)
                    report = evaluate_predictions(training, validation, predictions)
                    report["fit_and_validation_seconds"] = time.perf_counter() - started
                    report["parameters"] = params
                    if name == "route_time_median":
                        _, levels = model.named_steps["model"].predict_with_levels(model.named_steps["features"].transform(validation_X))
                        report["fallback_usage"] = {str(level): int(count) for level, count in zip(*np.unique(levels, return_counts=True))}
                    results[name] = report
                    model_dir = staging / name
                    model_dir.mkdir()
                    joblib.dump(model, model_dir / "model.joblib", compress=3)
                    model_hashes[name] = sha256(model_dir / "model.joblib")
                    # Verify that the artifact, including preprocessing, reproduces inference.
                    restored = joblib.load(model_dir / "model.joblib")
                    with threadpool_limits(limits=2):
                        np.testing.assert_allclose(restored.predict(validation_X.head(32)), predictions[:32], rtol=0, atol=1e-12)
                    write_json(model_dir / "metadata.json", {"model_name": name, "model_sha256": model_hashes[name],
                        "input_columns": INPUT_COLUMNS, "versions": provenance["versions"], "mlflow_run_id": run_id,
                        "code_sha256": provenance["code_sha256"], "parameters": params})
                    write_json(model_dir / "validation.json", report)
                    for key, value in report["overall"].items():
                        client.log_metric(run_id, "validation_" + key, value)
                    client.log_metric(run_id, "fit_and_validation_seconds", report["fit_and_validation_seconds"])
                    client.log_artifacts(run_id, str(model_dir), artifact_path="model")
                    for name_on_disk in ("data-manifest.json", "model-plan.md", "requirements-ml.lock", "pyproject.toml"):
                        client.log_artifact(run_id, str(staging / name_on_disk), artifact_path="reproducibility")
                    client.log_artifacts(run_id, str(staging / "source"), artifact_path="source")
                    client.set_terminated(run_id, "FINISHED")
                except Exception:
                    client.set_terminated(run_id, "FAILED")
                    raise
                LOGGER.info("%s: February MAE %.3f minutes", name, report["overall"]["mae_minutes"])
            winner = choose_winner(results)
            selection = {"selected_model": winner, "selected_model_sha256": model_hashes[winner],
                         "baseline_model_sha256": model_hashes["global_median"],
                         "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                         "test_month": "2024-03", "sample_size": configuration["sample_size"],
                         "seed": configuration["seed"], "mlflow_runs": runs, "provenance": provenance}
            write_json(staging / "selection.json", selection)
            write_json(staging / "validation.json", results)
            (staging / "report.md").write_text(comparison_markdown(results, winner), encoding="utf-8")
            client.set_tag(runs[winner], "selected", "true")
            client.log_artifact(runs[winner], str(staging / "selection.json"), artifact_path="selection")
            write_json(staging / "experiment.json", {"provenance": provenance, "outputs": output_hashes(staging)})
            staging.rename(target)
        LOGGER.info("Frozen model selection: %s", winner)
        return target


def load_selected(experiment_dir):
    """Load only locally trusted artifacts; hashes detect corruption, not malicious pickle."""
    experiment_dir = Path(experiment_dir)
    manifest = read_json(experiment_dir / "experiment.json")
    verify_outputs(experiment_dir, manifest)
    selection = read_json(experiment_dir / "selection.json")
    if versions() != selection["provenance"]["versions"]:
        raise ValueError("Model runtime versions differ from training; recreate the recorded environment")
    if prediction_code_fingerprint() != selection["provenance"]["prediction_code_sha256"]:
        raise ValueError("Model code differs from the frozen training code; restore its source snapshot")
    path = experiment_dir / selection["selected_model"] / "model.joblib"
    if sha256(path) != selection["selected_model_sha256"]:
        raise ValueError("Selected model checksum mismatch")
    return joblib.load(path), selection


def test_frozen(experiment_dir, dataset_dir, data_root, tracking_root):
    experiment_dir, dataset_dir, data_root = Path(experiment_dir).resolve(), Path(dataset_dir).resolve(), Path(data_root).resolve()
    model, selection = load_selected(experiment_dir)
    if sha256(dataset_dir / "manifest.json") != selection["provenance"]["data_manifest_sha256"]:
        raise ValueError("Training dataset manifest differs from frozen selection")
    verify_outputs(dataset_dir, read_json(dataset_dir / "manifest.json"))
    month = selection["test_month"]
    test_start, _ = month_bounds(month)
    _, validation_end = month_bounds(read_json(dataset_dir / "manifest.json")["provenance"]["config"]["validation_month"])
    if test_start < validation_end:
        raise ValueError("Holdout must follow validation")
    selection_hash = sha256(experiment_dir / "selection.json")
    target = data_root / "holdouts" / selection_hash[:16]
    with workspace_lock(data_root):
        if target.exists():
            manifest = read_json(target / "experiment.json")
            verify_outputs(target, manifest)
            if manifest["selection_sha256"] != selection_hash:
                raise ValueError("Holdout selection mismatch")
            LOGGER.info("Reusing recorded holdout result; do not tune against this month")
            return target
        # All selection and artifact checks above precede any access to March.
        source = data_root / "raw" / f"yellow_tripdata_{month}.parquet"
        receipt = download(f"{SOURCE_BASE}/{source.name}", source)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".holdout-", dir=target.parent) as temporary:
            staging = Path(temporary) / "test"
            staging.mkdir()
            with duckdb.connect() as connection:
                connection.execute("SET threads=2")
                connection.execute("SET memory_limit='1GB'")
                split = prepare(connection, source, month, staging / "test.parquet", selection["sample_size"], selection["seed"])
            sample, training = read_sample(staging / "test.parquet"), read_sample(dataset_dir / "train.parquet")
            baseline_path = experiment_dir / "global_median" / "model.joblib"
            if sha256(baseline_path) != selection["baseline_model_sha256"]:
                raise ValueError("Baseline model checksum mismatch")
            baseline = joblib.load(baseline_path)
            with threadpool_limits(limits=2):
                selected_report = evaluate_predictions(training, sample, model.predict(sample.loc[:, list(INPUT_COLUMNS)]))
                baseline_report = evaluate_predictions(training, sample, baseline.predict(sample.loc[:, list(INPUT_COLUMNS)]))
            report = {"selected_model": selection["selected_model"], "selected": selected_report,
                      "global_median": baseline_report, "split": split, "source": receipt,
                      "selection_sha256": selection_hash, "frozen_at_utc": selection["frozen_at_utc"],
                      "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
                      "relative_mae_improvement": 1 - selected_report["overall"]["mae_minutes"] / baseline_report["overall"]["mae_minutes"]}
            client, experiment_id = tracker(Path(tracking_root))
            run = client.create_run(experiment_id, tags={"mlflow.runName": "frozen_march_test", "phase": "final_test",
                "selected_model": selection["selected_model"], "selection_sha256": selection_hash})
            report["mlflow_run_id"] = run.info.run_id
            try:
                for key, value in selected_report["overall"].items():
                    client.log_metric(run.info.run_id, "test_" + key, value)
                write_json(staging / "test.json", report)
                client.log_artifact(run.info.run_id, str(staging / "test.json"))
                client.log_artifact(run.info.run_id, str(experiment_dir / "selection.json"))
                client.set_terminated(run.info.run_id, "FINISHED")
            except Exception:
                client.set_terminated(run.info.run_id, "FAILED")
                raise
            write_json(staging / "experiment.json", {"selection_sha256": selection_hash, "outputs": output_hashes(staging)})
            staging.rename(target)
        return target
