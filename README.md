# TripTime

[![TripTime CI](https://github.com/Shittu24/triptime-ml-engineering/actions/workflows/ci.yml/badge.svg)](https://github.com/Shittu24/triptime-ml-engineering/actions/workflows/ci.yml)

A trip-duration prediction service built to demonstrate entry-level machine learning engineering skills.

## Product

Given a NYC taxi pickup zone, intended destination zone, and departure time, estimate the trip duration in minutes. The intended destination is supplied by the caller. Historical drop-off zones are used as a proxy for that intended destination during training.

The project will demonstrate reproducible data processing, honest model evaluation, a tested prediction API, container deployment, and model lifecycle management.

## Current status

**Milestones 1-4 complete:** reproducible data processing, tracked models, final March evaluation, a FastAPI service, and Docker packaging. All 52 tests pass on Windows and Linux. The frozen model's container predictions match the saved examples. [GitHub Actions passed](https://github.com/Shittu24/triptime-ml-engineering/actions/runs/50220882326): lint, tests, failure detection, and synthetic container checks. Cloud deployment remains upcoming.

See the [API guide](docs/api.md), [service benchmark and tests](reports/milestone-3/report.md), [model comparison](reports/milestone-2/report.md), [model card](docs/model-card.md), and [implementation milestones](docs/milestones.md).

## Start with Docker

From the parent `Projects` directory, with Docker Desktop running and the local frozen model present:

```powershell
docker compose -f .\triptime\compose.yaml up --build -d
docker compose -f .\triptime\compose.yaml ps
```

Open http://127.0.0.1:8000/docs. Stop with `docker compose -f .\triptime\compose.yaml down`. If port 8000 is occupied, set `$env:TRIPTIME_PORT = '8001'` first. A fresh clone does not contain the trained artifact: see the [container and CI guide](docs/container-ci.md) for synthetic checks that need no taxi downloads, and the [model workflow](docs/model-workflow.md) to reproduce training.

## Start the prediction service

From inside the `triptime` directory in PowerShell, with the local frozen model present (run `cd .\triptime` first when starting in `Projects`):

```powershell
$env:TRIPTIME_EXPERIMENT_DIR = (Resolve-Path artifacts/experiments/213cefaae46efd68).Path
.\.venv\Scripts\python.exe -m uvicorn triptime.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Open http://127.0.0.1:8000/docs to try predictions. Endpoints: `/health`, `/ready`, `/model`, `/predict`, and `/predict/batch`. Batches contain 1-100 trips; requests are validated before model execution. This is a local service, with no public deployment or authentication yet.

Local warm HTTP benchmark: single-request p95 latency was **39.7-45.7 ms** across three repetitions; four concurrent single-trip clients measured **133.4-195.0 ms**. All **1,050 measured requests** succeeded. These synthetic loopback measurements are machine-specific, not a production capacity or latency guarantee. The benchmark script stops its temporary server after measuring.

## Selected model

The 31-leaf histogram gradient-boosted model was selected by February MAE, then frozen before March was downloaded. It retains its January-only fit; no February refit was performed.

| Candidate | February validation MAE (minutes) |
|---|---:|
| Global median | 7.890 |
| Route/time median with fallback | 4.691 |
| Gradient boosting, 15 leaves | 3.983 |
| Gradient boosting, 31 leaves | **3.816** |

On 100,000 accepted March trips, the frozen winner achieved **4.118-minute MAE** versus **8.365 minutes** for the global baseline, a **50.8% reduction**. March median absolute error was 2.560 minutes and P90 error was 8.947 minutes. Unseen routes remain difficult: their MAE was 13.021 minutes. These are offline results for filtered trips, not all-trip or live-service accuracy.

The complete feature transformer, category encoder, and estimator are saved together. Local MLflow contains four validation runs and one final-test run with model artifacts, parameters, metrics, source snapshots, and data provenance. March is now observed; future tuning needs a new untouched final holdout.

## First milestone

Build a reproducible offline baseline using NYC TLC yellow taxi records:

- January 2024: training.
- February 2024: validation and model selection.
- March 2024: reserved during model selection; evaluated after choices were frozen in milestone 2.
- Start with a deterministic sample for local development; document sample size, seed, filtering, and source checksums.

All three monthly files and required schemas have been verified. March was first accessed after model selection was frozen. This initial experiment is not evidence of year-round performance.

The first baseline predicts the training-set median duration. Milestone 2 adds a route/time baseline and two gradient-boosted candidates. Reports include MAE in minutes, median absolute error, and 90th-percentile absolute error, with breakdowns by route frequency and departure hour, plus coverage and excluded records.

## Measured baseline

Training uses 100,000 sampled January trips; validation uses 100,000 sampled February trips. The constant prediction is **11.683 minutes**.

| February validation metric | Minutes |
|---|---:|
| Mean absolute error | 7.890 |
| Median absolute error | 5.250 |
| 90th-percentile absolute error | 17.618 |

The pipeline examined 5,972,150 raw rows across both months. Its quality/scope rules retained 97.75% of January records and 97.88% of February records before sampling. These errors describe accepted trips lasting 1–120 minutes, not every possible trip. This establishes a benchmark to improve, not a deployment-ready predictor.

## Data and prediction contract

Source: [NYC TLC trip records](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

- Target: drop-off timestamp minus pickup timestamp, in minutes.
- Inputs: pickup zone, intended destination zone, and departure time in NYC local time.
- Exclude actual trip distance, fare, tip, payment information, and drop-off time from features because they are unavailable at request time.
- Fit transformations and aggregate features on training data only.
- Timestamps are treated as NYC local wall time. Trips on daylight-saving transition dates are excluded conservatively; see the documented filtering policy.
- Historical replay will simulate arriving trips and delayed outcomes; it will be labeled as a simulation. TLC files are not a live trip feed.
- Source conditions, limitations, attribution, and the decision not to redistribute trip-level data are documented in [data decisions](docs/data-decisions.md).

## Planned stack

Python, DuckDB/SQL, scikit-learn, FastAPI, pytest, MLflow, Docker, GitHub Actions, and AWS. Add dependencies at the milestone that needs them and record reproducible versions. Cloud resource selection and cost estimates will precede deployment.

## Run locally

Requires Python 3.12 or newer; the dependency lock was resolved on Windows with Python 3.13.7. From this directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m triptime baseline
.\.venv\Scripts\python.exe -m pytest -q
```

The first baseline run downloads approximately 100 MB of source Parquet data. Subsequent runs verify the cached files. DuckDB processing uses two threads and a 1 GB database memory limit; allow additional memory for Python and the OS. This setup was tested on Windows with Python 3.13.7.

For a smaller development sample (the raw downloads are still the same size):

```powershell
.\.venv\Scripts\python.exe -m triptime baseline --sample-size 10000 --seed 42
```

The command prints the report and manifest paths under `data/runs/<run-id>/`. Each run contains training/validation Parquet samples, metrics JSON, a Markdown report, and a manifest recording source/output checksums, schemas, counts, configuration, code fingerprint, and runtime versions. Same-input reruns verify and reuse the completed run. New configurations or code create a separate run.

Use `python -m triptime baseline --help` with the virtual environment's Python to see options. The default command never reads March. `reports/milestone-1/` contains a small snapshot of aggregate results and provenance suitable for version control; trip-level files remain ignored.

## Read the implementation

To reuse the completed model experiment locally:

```powershell
.\.venv\Scripts\python.exe -m triptime train --dataset-run data/runs/3880b0ad3a3891cc
.\.venv\Scripts\python.exe -m triptime predict --experiment artifacts/experiments/213cefaae46efd68 --input examples/trips.json
.\.venv\Scripts\python.exe -m triptime evaluate-test --experiment artifacts/experiments/213cefaae46efd68 --dataset-run data/runs/3880b0ad3a3891cc
```

The test command above verifies and reuses its frozen result. Training reuses only an identical code/data/runtime fingerprint; later source changes may create a new experiment. The existing frozen model remains usable because its prediction code is unchanged. On a fresh machine, use the dataset and experiment directories printed by your commands. See [model workflow](docs/model-workflow.md) for MLflow UI instructions, artifact trust, and reproduction details.

Follow the execution path: `__main__.py` parses CLI arguments; `pipeline.py` coordinates a run; `download.py` manages source integrity; `data.py` filters and samples with SQL; `baseline.py` fits the median and computes validation metrics.

For milestone 2, `features.py` defines the shared request-to-feature transformation; `models.py` defines fixed candidates and fallback behavior; `evaluation.py` computes comparable metrics and slices; `training.py` manages MLflow, model artifacts, frozen selection, and holdout evaluation.

For milestone 3, `api.py` loads the frozen artifact, validates HTTP requests, and serves predictions through one bounded inference worker. `scripts/benchmark_api.py` checks real HTTP parity and measures local latency/throughput. `tests/test_api.py` exercises validation, limits, readiness, inference errors, and overload behavior.

Key learning points: why chronological splits matter, why post-trip fields leak information, why a median is a useful MAE baseline, and how checksums plus manifests make an experiment auditable.

## Living progress report

The [project progress PDF](output/pdf/triptime-progress.pdf) summarizes completed milestones, measured results, engineering decisions, and next steps. Refresh it at each milestone completion by updating `docs/progress.json` and the milestone evidence, then running:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-report.txt
.\.venv\Scripts\python.exe scripts/build_progress_pdf.py
```

Reporting dependencies are optional and separate from the ML pipeline. Render and visually review the regenerated PDF before sharing it. The project-level `AGENTS.md` records this ongoing update requirement.

## Project layout

```text
docs/               Project decisions and implementation milestones
src/triptime/       Application package
tests/              Synthetic-data and download/pipeline tests
reports/            Small aggregate result snapshots for the portfolio
data/               Local raw files and versioned runs (Git-ignored)
pyproject.toml      Package configuration
requirements-dev.lock  Pinned application and test dependencies
```

Large datasets, trained artifacts, local environments, and secrets are excluded from Git.
