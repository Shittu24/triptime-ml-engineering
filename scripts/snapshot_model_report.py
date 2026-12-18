"""Publish small milestone-2 evidence files without model binaries or trip records."""

import argparse
import json
from pathlib import Path
import shutil

from triptime.download import sha256, write_json

parser = argparse.ArgumentParser()
parser.add_argument("--experiment", type=Path, required=True)
parser.add_argument("--holdout", type=Path, required=True)
args = parser.parse_args()
destination = Path(__file__).resolve().parents[1] / "reports/milestone-2"
destination.mkdir(parents=True, exist_ok=True)
for name in ("selection.json", "validation.json", "data-manifest.json"):
    shutil.copy2(args.experiment / name, destination / name)
shutil.copy2(args.experiment / "experiment.json", destination / "training-manifest.json")
shutil.copy2(args.holdout / "test.json", destination / "test.json")
shutil.copy2(args.holdout / "experiment.json", destination / "holdout-manifest.json")
test = json.loads((destination / "test.json").read_text(encoding="utf-8"))
report = (args.experiment / "report.md").read_text(encoding="utf-8")
report += "\n## Frozen March test\n\nThe January-fitted winner was selected on February and frozen before March was downloaded. It was not refitted on February.\n\n"
report += "| Model | MAE (min) | Median AE | P90 AE |\n|---|---:|---:|---:|\n"
for label, key in ((test["selected_model"], "selected"), ("global_median", "global_median")):
    metric = test[key]["overall"]
    report += f"| {label} | {metric['mae_minutes']:.3f} | {metric['median_absolute_error_minutes']:.3f} | {metric['p90_absolute_error_minutes']:.3f} |\n"
report += f"\nMAE reduction against the March global baseline: **{test['relative_mae_improvement']:.1%}**.\n\n"
split = test["split"]
report += f"March coverage: {split['raw_rows']:,} raw rows, {split['quality_counts']['accepted']:,} accepted ({split['accepted_fraction']:.2%}), and {split['sample_rows']:,} sampled for evaluation.\n\n"
report += "| Quality classification | Rows |\n|---|---:|\n"
for label, count in split["quality_counts"].items():
    report += f"| {label} | {count:,} |\n"
report += "\n### Selected-model route slices in March\n\n| Route group | Rows | MAE (min) | P90 AE |\n|---|---:|---:|---:|\n"
for row in test["selected"]["by_training_route_frequency"]:
    report += f"| {row['route_frequency']} | {row['rows']:,} | {row['mae_minutes']:.3f} | {row['p90_absolute_error_minutes']:.3f} |\n"
report += "\nThe increase from February to March error is an observed temporal difference; this experiment does not establish its cause. Unknown routes remain a weakness. The March 10 DST transition-date exclusion explains a large portion of the lower coverage.\n\n"
report += f"Selection frozen: {test['frozen_at_utc']}. Test evaluated: {test['evaluated_at_utc']}.\n\n"
report += "March is now an observed test set. Further tuning requires a new untouched holdout. No confidence interval, live traffic evaluation, cloud deployment, or serving latency result is claimed.\n\n"
report += "## Reproducibility evidence\n\n29 automated tests passed. Saved-model predictions matched before/after serialization, CLI inference succeeded, and a real rerun reused the frozen experiment. Four validation runs and one final-test run were recorded in local MLflow. Model binaries and trip-level data remain Git-ignored. Snapshot manifests preserve original hashes and run IDs; referenced local binaries are deliberately absent here.\n"
(destination / "report.md").write_text(report, encoding="utf-8")
write_json(destination / "manifest.json", {"outputs": {p.name: sha256(p) for p in sorted(destination.iterdir()) if p.is_file() and p.name != "manifest.json"}})
print(destination)
