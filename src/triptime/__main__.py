"""Command-line entry point for the offline baseline pipeline."""

import argparse
from http.client import HTTPException
import logging
from pathlib import Path

import duckdb

from triptime.pipeline import Config, run


def main() -> None:
    parser = argparse.ArgumentParser(description="TripTime reproducible offline baseline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    baseline = subparsers.add_parser("baseline", help="Download, validate, sample, and evaluate")
    baseline.add_argument("--data-dir", type=Path, default=Path("data"))
    baseline.add_argument("--train-month", default="2024-01")
    baseline.add_argument("--validation-month", default="2024-02")
    baseline.add_argument("--sample-size", type=int, default=100_000, help="Maximum accepted rows per month")
    baseline.add_argument("--seed", type=int, default=42)
    train_parser = subparsers.add_parser("train", help="Compare fixed candidates on February and freeze selection")
    train_parser.add_argument("--dataset-run", type=Path, required=True)
    train_parser.add_argument("--artifacts-dir", type=Path, default=Path("artifacts/experiments"))
    train_parser.add_argument("--tracking-dir", type=Path, default=Path("mlruns"))
    test_parser = subparsers.add_parser("evaluate-test", help="Evaluate the frozen selection on March")
    test_parser.add_argument("--experiment", type=Path, required=True)
    test_parser.add_argument("--dataset-run", type=Path, required=True)
    test_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    test_parser.add_argument("--tracking-dir", type=Path, default=Path("mlruns"))
    predict_parser = subparsers.add_parser("predict", help="Predict from a trusted local frozen artifact")
    predict_parser.add_argument("--experiment", type=Path, required=True)
    predict_parser.add_argument("--input", type=Path, required=True, help="JSON array of trip requests")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if arguments.command == "baseline":
            target = run(arguments.data_dir, Config(arguments.train_month, arguments.validation_month,
                                                   arguments.sample_size, arguments.seed))
        elif arguments.command == "train":
            from triptime.training import train
            target = train(arguments.dataset_run, arguments.artifacts_dir, arguments.tracking_dir)
        elif arguments.command == "evaluate-test":
            from triptime.training import test_frozen
            target = test_frozen(arguments.experiment, arguments.dataset_run, arguments.data_dir, arguments.tracking_dir)
        else:
            import json
            from threadpoolctl import threadpool_limits
            from triptime.training import load_selected
            model, selection = load_selected(arguments.experiment)
            with threadpool_limits(limits=2):
                predictions = model.predict(json.loads(arguments.input.read_text(encoding="utf-8")))
            print(json.dumps({"model": selection["selected_model"], "model_sha256": selection["selected_model_sha256"],
                              "duration_minutes": predictions.tolist()}, indent=2))
            return
    except (ValueError, OSError, HTTPException, duckdb.Error) as error:
        parser.exit(1, f"Pipeline failed: {error}\n")
    print(f"Results: {target}")


if __name__ == "__main__":
    main()
