# Training, tracking, and inference

## Reproduce the fixed experiment

Run from the project root after installing the current requirements-dev.lock and editable package. Milestone 1's immutable run is `data/runs/3880b0ad3a3891cc`. On a new machine, run the baseline command and use its printed directory instead; the run ID can differ when source code or runtime versions differ.

```powershell
.\.venv\Scripts\python.exe -m triptime train --dataset-run data/runs/3880b0ad3a3891cc
```

The command prints a directory under `artifacts/experiments/`. It contains each candidate's complete preprocessing/model pipeline, validation metrics, source snapshot, dependency lock, original data manifest, and frozen selection. Its output manifest protects integrity; rerunning the same experiment reuses it. New source code or runtime versions create a new experiment. The original source checksum is recorded even when no Git commit exists; `git_revision` explicitly reports an uncommitted local workspace in that case.

All four candidates use the same January sample and are compared against February. The best February MAE determines the winner; March is inaccessible from the training code. The route/time candidate includes documented fallback levels; both boosted candidates treat zones as categories rather than ordered geographic distances. See [the predeclared model plan](model-plan.md).

## Final holdout and inference

Replace EXPERIMENT_DIRECTORY with the directory printed by training:

```powershell
.\.venv\Scripts\python.exe -m triptime evaluate-test --experiment EXPERIMENT_DIRECTORY --dataset-run data/runs/3880b0ad3a3891cc
.\.venv\Scripts\python.exe -m triptime predict --experiment EXPERIMENT_DIRECTORY --input examples/trips.json
```

The final evaluation verifies frozen artifacts before downloading March. It uses unchanged filtering and sampling, scores the selected model and the original global baseline, and writes `test.json` plus test-data lineage under `data/holdouts/`. A repeated call reuses its recorded results. Once March has been observed, it is not an untouched holdout for future modeling iterations. No refit on February is performed before testing.

The inference command accepts a JSON array with pickup_zone, dropoff_zone (intended destination), and pickup_at (timezone-naive NYC local timestamp). Extra fields cannot become model features. The serialized pipeline derives hour and weekday, encodes zones if needed, and predicts minutes. Invalid zones, missing values, and DST transition dates fail the request contract. Use only trusted local joblib artifacts: checksums detect accidental corruption, not a malicious pickle and forged manifest. Source and runtime compatibility are checked before loading.

## Inspect MLflow locally

Tracking uses a local SQLite database and local artifacts. No remote tracking service or paid cloud resource is required.

```powershell
.\.venv\Scripts\mlflow.exe server --backend-store-uri sqlite:///mlruns/mlflow.db --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000 and choose `TripTime-duration`. Validation runs include parameters, aggregate metrics, complete model artifacts, detailed slices, code snapshots, dependency pins, and data manifests. The selected run has a `selected=true` tag and selection artifact. A separate final-test run records March metrics. These are tracked artifacts; this milestone does not claim a deployed endpoint or model-registry promotion workflow.

## Engineering constraints

- CPU work is limited to two threads during fitting and prediction. Boosting has fixed iteration counts; no random internal validation split is used.
- Zone encoding is fitted on January only. It caps category count for histogram bin compatibility and maps unknown categories to a missing category handled by the estimator.
- Source/sample checksums bind each experiment to its data. Staged output folders prevent partially trained experiments from appearing complete.
- MLflow failures abort the experiment rather than silently losing tracking. Interrupted attempts may leave explicitly failed/incomplete tracking runs; their local staged artifacts are not promoted.
- Prediction code hashes cover data.py, features.py, and models.py. This allows new API modules to use a frozen model while detecting incompatible edits to its preprocessing or estimator implementation.
- Accuracy is measured only for accepted 1-120 minute trips. There is no confidence interval, causal attribution, live traffic evaluation, or serving latency benchmark in this milestone.
