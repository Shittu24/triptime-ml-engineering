# Implementation milestones

## 1. Reproducible data and baseline

**Completed December 17, 2026.** The CLI ran on January/February 2024 TLC files, produced 100,000-row samples, and measured a 7.890-minute February MAE for the global-median baseline. Fourteen automated tests pass. See [results](../reports/milestone-1/report.md) and [decisions](data-decisions.md). March remains untouched.

Implement a CLI for download, validation, preprocessing, and baseline evaluation. Use SQL for selection and aggregation. Downloads must tolerate retries; reruns must not duplicate records or silently overwrite different source content. Store a manifest with source URLs, checksums, schema, row counts, filtering, sampling seed, and split boundaries.

Done when a documented command recreates a baseline report and meaningful tests cover duration calculations, invalid records, split boundaries, and leakage-sensitive transformations. Report errors and coverage without inventing target improvements in advance.

## 2. Trained model and experiment tracking

**Completed December 17, 2026.** Compared four fixed candidates on February, selected the 31-leaf boosted model (MAE 3.816 minutes), and froze its artifact before March access. March MAE was 4.118 minutes versus 8.365 for the global baseline. All 29 tests passed; local MLflow recorded four validation runs and one test run. See [results](../reports/milestone-2/report.md), [model card](model-card.md), and [workflow](model-workflow.md). March is now observed and cannot serve as an untouched holdout for future tuning.

Compare a global median baseline, a route/time median baseline with explicit fallback, and a scikit-learn gradient-boosted model. Track configuration, code revision, data manifest, metrics, and artifacts in MLflow. Select on validation only; run final test evaluation after choices are frozen.

Done when an experiment can be reproduced and its artifact includes the preprocessing needed for inference. Explain weaknesses for rare routes and temporal shifts. Use the same feature-building implementation for training and serving.

## 3. Prediction service

**Completed December 17, 2026.** Built the local FastAPI service with single/batch prediction, request validation, model metadata, readiness/liveness, request IDs, and bounded CPU inference. All 52 tests passed. Real HTTP outputs matched the frozen artifact; all 1,050 measured benchmark requests succeeded. Single-request p95 latency ranged from 39.7 to 45.7 ms across three local repetitions. See [API guide](api.md) and [benchmark evidence](../reports/milestone-3/report.md). The temporary benchmark server was stopped; no public deployment or authentication is claimed.

Build FastAPI endpoints for health, readiness, model metadata, and prediction. Validate zones and timestamps, return the model version, and specify behavior for unsupported inputs. Add batch prediction. Load a trusted, versioned artifact on startup and fail readiness when it cannot load.

Done when integration tests exercise successful predictions, bad requests, and unavailable artifacts. Measure latency and throughput under a documented workload and machine configuration.

## 4. Container and continuous integration

**Completed December 17, 2026.** Added Docker and Compose with a non-root, read-only runtime and external model mount. All 52 tests pass on Windows, Linux, and a fresh GitHub-hosted checkout. CI rejects an injected failing assertion; synthetic and real-model container checks pass. The frozen model predictions match saved Windows examples. See [container guide](container-ci.md), [evidence](../reports/milestone-4/report.md), and [passing CI run](https://github.com/Shittu24/triptime-ml-engineering/actions/runs/50220882326). Cloud deployment remains milestone 5.

Package the service with Docker. Use GitHub Actions for linting and unit/integration checks on changes. Keep automated tests small and independent of full external downloads. Record dependency versions and verify a clean setup.

Done when a fresh checkout can build and run the container using documented commands and CI rejects a deliberately broken change.

## 5. Cloud deployment and operations

Choose an AWS deployment based on the small service's requirements and an explicit budget. Use least-privilege identity, external configuration, bounded logging, and reproducible infrastructure. Document creation and teardown.

Monitor request errors and latency, input quality, feature distribution changes, and model error when labels arrive. Data drift alone must not trigger automatic promotion. Use historical replay to demonstrate these flows.

Done when a deployed version can be identified, smoke-tested, and rolled back to a prior artifact. Demonstrate a bad data batch being rejected and a candidate failing a release gate.

## 6. Portfolio delivery

Produce an architecture diagram, brief demo video, model/data documentation, benchmark report, cost notes, and a runbook. Describe measured achievements honestly and distinguish replayed behavior from real production traffic.

Done when another person can reproduce the local workflow and the author can explain data leakage, deployment tradeoffs, failure handling, and rollback without relying on the demo UI.

## Deliberate scope

One prediction task, one cloud, CPU training, and a simple API first. Kubernetes, Kafka, a feature-store service, deep learning, and elaborate dashboards are optional later work justified by measured needs.
