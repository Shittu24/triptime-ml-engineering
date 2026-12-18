# Prediction service

## Start locally

Use the project virtual environment and trusted milestone 2 artifact. In PowerShell, from the project root:

```powershell
$env:TRIPTIME_EXPERIMENT_DIR = (Resolve-Path artifacts/experiments/213cefaae46efd68).Path
.\.venv\Scripts\python.exe -m uvicorn triptime.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Open http://127.0.0.1:8000/docs for the interactive API documentation. OpenAPI is at `/openapi.json`. Stop the server with Ctrl+C. The service is local-only by default and has no authentication or TLS; public deployment is a later milestone. Only local artifacts created by this project should be trusted and loaded.

The environment variable is read once at startup. The service verifies source compatibility, dependency versions, artifact checksums, and a smoke prediction before becoming ready. It does not train, download data, or contact a remote tracking server. Model replacement requires a restart; there is no hot reload.

## Endpoints

| Method and route | Behavior |
|---|---|
| `GET /health` | Process liveness, even when a model cannot load |
| `GET /ready` | 200 only after successful model initialization; otherwise 503 |
| `GET /model` | Frozen model identity, version hash, input contract, limits, and scope |
| `POST /predict` | Predict one trip; return minutes, model name/hash, and request ID |
| `POST /predict/batch` | Predict 1-100 trips in input order; validation is all-or-nothing |

Each HTTP response carries `X-Request-ID` and `X-Process-Time-Ms`. The latter is server middleware elapsed time, not end-to-end client latency. Request logs contain a generated ID, method, matched route, status, and duration; request bodies and query strings are not logged by this middleware. The example startup command disables Uvicorn's separate access log.

## Request examples

Single trip:

```json
{"pickup_zone":161,"dropoff_zone":236,"pickup_at":"2024-04-15T08:30:00"}
```

Batch:

```json
{"trips":[
  {"pickup_zone":161,"dropoff_zone":236,"pickup_at":"2024-04-15T08:30:00"},
  {"pickup_zone":132,"dropoff_zone":161,"pickup_at":"2024-04-15T17:00:00"}
]}
```

PowerShell request, in another terminal:

```powershell
$tripRequest = '{"pickup_zone":161,"dropoff_zone":236,"pickup_at":"2024-04-15T08:30:00"}'
Invoke-RestMethod -Uri http://127.0.0.1:8000/predict -Method Post -ContentType application/json -Body $tripRequest
```

Zone fields must be JSON integers 1-263; booleans, numeric strings, unknown zone IDs, and fractional numbers are rejected. `dropoff_zone` means intended destination. Timestamps require an ISO string with `T`, a year from 2007 through 2099, and no timezone suffix/offset. They represent NYC local wall time. Numeric epochs, date-only values, nonexistent/ambiguous DST transition dates, missing fields, and extra fields are rejected. The API is deliberately stricter about extra fields than the underlying training transformer.

The API rejects the entire NYC DST transition date, matching the initial modeling scope. The saved pipeline still derives features; API validation does not replace or duplicate model feature engineering. Predictions are not clipped or rounded to claim extra accuracy. See [the model card](model-card.md) for conditional 1-120 minute evaluation scope and unseen-route limitations.

## Failure and capacity behavior

- Invalid inputs: 422 with field-level errors; error responses omit the original body values.
- Bodies larger than 256 KiB: 413, including chunked requests without Content-Length.
- Missing, corrupted, or incompatible artifacts: startup logs the diagnostic; readiness, metadata, and prediction return 503. Liveness stays 200. Fix configuration/artifacts and restart.
- Unexpected prediction failure or non-finite output: 500, then the model is marked unavailable and readiness returns 503. Restart after investigating. Public responses omit internal stack traces and paths.
- Four inference requests at most may be outstanding per process (one executing, up to three queued). Excess requests return 503 with `Retry-After: 1`.
- CPU inference runs in one executor thread with two native computation threads. The event loop remains available for health checks. A disconnected caller does not prematurely release the inference slot while CPU work continues.
- A batch counts as one outstanding request. Large batches can delay single predictions; the cap limits that tradeoff, but this is not a fairness or SLA guarantee.

## Verification and benchmarking

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/benchmark_api.py --experiment artifacts/experiments/213cefaae46efd68
```

The benchmark creates its own temporary loopback Uvicorn process, checks HTTP predictions against the frozen artifact, measures warm single/batch workloads, writes evidence under `reports/milestone-3/`, then stops its owned server. It does not leave a public or background service running. See `benchmark.json` for hardware, runtime, exact request counts, concurrency, warmups, model/source hashes, and latency definitions. The load is repeated synthetic examples and does not represent production traffic. It does not re-evaluate or tune model accuracy against March.
