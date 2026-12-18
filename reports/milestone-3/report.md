# Milestone 3: prediction service

## Delivered

A FastAPI service around the unchanged frozen milestone-2 model, with single and ordered batch inference, readiness/liveness, metadata, OpenAPI documentation, strict request validation, bounded CPU work, request IDs, and structured request logs.

**52 automated tests passed.** API tests cover valid predictions, batch order, bad inputs, malformed JSON, limits, failed startup, unavailable artifacts, inference failure, and overload behavior. The full suite also retains data/model checks. One upstream Starlette warning notes future migration from httpx to httpx2; the current pinned test client works.

The real loopback HTTP check matched single and batch predictions to the frozen artifact within 1e-12. The model was not retrained, and March accuracy was not re-evaluated.

## HTTP contract

| Endpoint | Result |
|---|---|
| GET /health | Process liveness |
| GET /ready | Model readiness, 503 if unavailable |
| GET /model | Frozen model identity and supported inputs |
| POST /predict | One prediction with model hash and request ID |
| POST /predict/batch | 1-100 predictions in request order |

API input rules: integer zone IDs 1-263, NYC local ISO timestamp with a T separator, years 2007-2099, no timezone offset, no DST transition dates, and no extra fields. Requests over 256 KiB receive 413; invalid inputs receive 422. Batch validation is all-or-nothing.

Four prediction requests at most may be outstanding per process. A single executor runs inference with two native computation threads. Excess work receives 503 with Retry-After. Unexpected model failure returns 500 and marks readiness unavailable. A disconnected caller's unfinished work retains its slot. Liveness remains responsive during blocked inference.

## Local HTTP benchmark

Measured: 2026-12-17T19:34:46.968131+00:00. Model: `hist_gradient_boosting_31`.

Model SHA-256: `e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24`.

Machine: Windows-11-10.0.26300-SP0; AMD64 Family 23 Model 96 Stepping 1, AuthenticAMD; 12 logical CPUs.

Runtime: fastapi 0.168.1, httpx 0.29.0, python 3.13.7, scikit-learn 1.10.0, uvicorn 0.58.0.

Startup-to-ready observation: 10.75 seconds, including imports, checksum verification, model loading, warmup, and readiness polling. This is one observation, not a cold-start distribution.

Workload: repeated synthetic examples, local loopback HTTP/1.1 with persistent connections, one Uvicorn worker, one inference worker, two native threads. Each scenario ran three repetitions with 10 excluded warmup requests per repetition. Percentiles below are end-to-end client latency of successful requests.

| Endpoint | Concurrency | Trips/request | Repeat | Requests | p50 ms | p95 ms | p99 ms | Requests/s | Trips/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| /predict | 1 | 1 | 1 | 100 | 30.07 | 39.72 | 45.30 | 32.09 | 32.09 |
| /predict | 1 | 1 | 2 | 100 | 29.36 | 43.67 | 49.30 | 32.54 | 32.54 |
| /predict | 1 | 1 | 3 | 100 | 32.32 | 45.65 | 47.08 | 30.22 | 30.22 |
| /predict | 4 | 1 | 1 | 200 | 140.86 | 195.01 | 212.73 | 27.13 | 27.13 |
| /predict | 4 | 1 | 2 | 200 | 132.13 | 181.95 | 314.81 | 28.66 | 28.66 |
| /predict | 4 | 1 | 3 | 200 | 114.11 | 133.38 | 142.72 | 34.53 | 34.53 |
| /predict/batch | 1 | 32 | 1 | 50 | 29.46 | 37.43 | 50.25 | 32.50 | 1040.13 |
| /predict/batch | 1 | 32 | 2 | 50 | 29.55 | 43.98 | 45.31 | 31.16 | 997.26 |
| /predict/batch | 1 | 32 | 3 | 50 | 31.21 | 37.10 | 40.96 | 31.77 | 1016.61 |

All **1,050 measured requests** returned HTTP 200. Warmups and smoke checks are excluded from that count. Overload rejection is tested separately; this benchmark does not estimate the maximum sustainable capacity.

## Limits and reproduction

Local warm-request measurements, not a capacity SLA. Client/server share a Windows workstation. Startup includes imports, model verification, warmup and polling. Ten warmups per repetition are excluded from throughput and latency. No TLS, cloud networking, sustained-load test, or cold-start distribution. Percentiles use successful requests only; status counts are included.

The service is not deployed publicly and has no authentication, TLS, rate limiting across clients, or production monitoring. Large batches may delay single predictions. Local timings vary with machine load, power state, and logging. No service-level guarantee is implied.

Run/start and benchmark instructions: [API guide](../../docs/api.md). The benchmark owns and stops its temporary local server; no background server is left running. `openapi.json`, `example-response.json`, `benchmark.json`, and `tests.xml` preserve the API contract and verification evidence.
