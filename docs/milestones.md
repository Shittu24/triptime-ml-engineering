# Implementation milestones

## Revised execution order (December 22, 2026)

Milestones 1-4, 7 and 8 are complete. Next: **9 grounded assistant**, followed by **10 local MLOps**, using the existing verified API; AWS deployment (5) and portfolio delivery (6) remain deferred. A comprehensive whole-project study guide is planned for detailed understanding. Milestone numbers preserve existing history. See [extension scope and acceptance criteria](extension-scope.md).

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

**Next milestone. Infrastructure work is planned.**

The project owner added Terraform and Kubernetes to Stage 7 for hands-on ML infrastructure practice. The original roadmap covers AWS, Docker, GitHub Actions, MLflow and monitoring. These two additions are specific to TripTime.

1. Audit the repository and verify the image, dependency locks and model checksum. Confirm which components can run in the serving image. The browser assistant currently uses a separate Python environment.
2. Run one local Kubernetes exercise with the prediction API. Use a Deployment and internal Service, CPU and memory limits, a read-only model mount and the existing health and readiness endpoints. Verify the model identity and saved predictions through the Service, then remove the demo resources. Record the manifests and checks. No hosted cluster is planned.
3. Define the temporary AWS resources in Terraform. Review formatting, validation, a sanitized plan, cost estimate and teardown steps before provisioning. Keep credentials, state, saved plans and trained artifacts out of Git. Use GitHub Actions for offline checks and record MLflow run and model identities with the deployment evidence.

Deploy only the components required for the final demonstration in one temporary AWS environment, with an explicit budget and maximum runtime. Use least-privilege identity, external configuration and bounded logging. Reuse milestone 10's release and rollback procedure.

Do not build a second monitoring platform or repeat the local replay suite as a new cloud workstream. Assistant hosting is conditional on demo requirements and measured cost/resource suitability.

Done when the demo's access controls, health, version identity, responses and reused rollback procedure are verified, demo/cost evidence is captured, and the temporary resources are torn down. Check for residual billable resources; retain them only with explicit user agreement. A permanently running service is not required.

## 6. Portfolio delivery

**Deferred until deployment.** Ongoing documentation and milestone PDF updates continue.

Produce an architecture diagram, brief demo video, model/data documentation, benchmark report, cost notes, and a runbook. Describe measured achievements honestly and distinguish replayed behavior from real production traffic.

Done when another person can reproduce the local workflow and the author can explain data leakage, deployment tradeoffs, failure handling, and rollback without relying on the demo UI.

## 7-10. Learning extensions

7. PyTorch predictor (**completed December 22, 2026**): isolated CPU environment, four configurations/two seeds, April training and May selection, sealed June evaluation, MLflow checkpoints/curves, direct inference benchmark and regression checks. June MAE was 4.467 minutes for the selected MLP versus 4.395 for April-refitted boosting; the neural candidate fails the predefined accuracy gates. Retain boosting and preserve the original API artifact. All 58 optional-environment tests pass locally; core CI skips neural tests without PyTorch. See [frozen protocol](pytorch-experiment-plan.md), [measured report](../reports/milestone-7/report.md), and [learning review](pytorch-workflow.md). Owner mastery is not inferred from engineering completion.
8. Transformers/Hugging Face (**completed December 23, 2026 by user agreement**): one pinned local instruction model and embedding model; recorded tokens, attention masks, sentence vectors, six generated examples, three similarity queries, timings/memory and offline replay. All 60 isolated-environment tests pass. The generator invented a travel time and accepted a false neural-model premise; it remains a learning demonstration. Two answers were supported, one partially supported and three failed in this small fixed exercise. See [evidence](../reports/milestone-8/report.md) and [review questions](transformers-workflow.md). Detailed understanding will be addressed through the planned comprehensive whole-project study guide; completion does not assert demonstrated mastery.
9. Grounded assistant (**completed locally December 24, 2026**): revised extractive documentation retrieval with citations and one validated prediction call. All 77 isolated-environment tests pass; core environment has 52 passes and four optional skips. The sealed revision passed all 30 fresh cases: 6/6 documentation (gate 5/6), 6/6 exact API predictions and 18/18 negative cases. Preserved the original 28/30 failure and its source/index/output identities. Two known failures were promoted to development; no final cases were rescored or tuned after access. See [revision evidence](../reports/milestone-9/revision-1/report.md), [original result](../reports/milestone-9/report.md), and [workflow](assistant-workflow.md). This is a small visible regression suite, not broad reliability certification. Detailed understanding belongs in the whole-project study guide.
10. Local MLOps. **Completed locally December 24, 2026.** The release workflow rejected the neural candidate on two accuracy gates. Corruption of a disposable model copy triggered one alert after two consecutive HTTP 503 responses. Restoring release A and verifying all ten replay predictions took 11.42 seconds. The two configurations shared the same model. See the [evidence](../reports/milestone-10/report.md) and [runbook](../docs/mlops-workflow.md).

Detailed inclusions, exclusions, learning mappings and completion gates are in [extension-scope.md](extension-scope.md).

## 10.5. Local demonstration interface

Completed December 30, 2026 as a supplement to the ten milestones. User-approved HTML, CSS and vanilla JavaScript expose the existing FastAPI and retrieval workflows via [the browser demo](../README.md#local-browser-demo). [Browser checks](../reports/milestone-10.5/report.md) cover the example prediction, citation, validation and mobile navigation. The local interface is separate from the frozen evaluation.

## 10.6. Conversational assistant pilot

The local chat adds one-turn topic memory, FLAN-T5 Large generation, citations and fallback to the existing MiniLM, LangChain and LangGraph workflow. The prediction API remains the sole source of duration estimates. See the [pilot checks and limits](../reports/milestone-10.6/report.md).

## Deliberate scope

One prediction task, one bounded neural experiment, one small read-only assistant, and local operations before cloud deployment. No Spark rewrite, repeated data-engineering coursework, Kafka, Kubernetes, unrestricted SQL, or paid compute in the extension phase.
