"""Create a clearly labeled synthetic model for packaging checks, never accuracy claims."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

import joblib

from triptime.download import sha256, write_json
from triptime.models import candidates
from triptime.training import output_hashes, prediction_code_fingerprint, versions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("Synthetic artifact destination must be empty")
    args.output.mkdir(parents=True, exist_ok=True)
    model = candidates()["global_median"]
    model.fit([{"pickup_zone": 161, "dropoff_zone": 236, "pickup_at": "2024-01-02T08:30:00"}] * 3, [10, 15, 20])
    directory = args.output / "synthetic_global_median"
    directory.mkdir()
    joblib.dump(model, directory / "model.joblib")
    write_json(args.output / "selection.json", {
        "selected_model": "synthetic_global_median", "selected_model_sha256": sha256(directory / "model.joblib"),
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(), "purpose": "CI synthetic packaging check only",
        "provenance": {"versions": versions(), "prediction_code_sha256": prediction_code_fingerprint()},
    })
    write_json(args.output / "experiment.json", {"outputs": output_hashes(args.output)})
    print(args.output)


if __name__ == "__main__":
    main()
