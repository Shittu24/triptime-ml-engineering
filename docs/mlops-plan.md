# Milestone 10: bounded local release and recovery demonstration

Prepared December 24, 2026, before the demonstration. Capability: reject an ineligible model, identify verified service releases, detect one replayed operational fault and restore the previous release. Roadmap: MLOps/monitoring using existing Python, MLflow experiment evidence, FastAPI, HTTPX, pytest and reporting tools. Existing Docker/CI packaging remains the foundation; this local demo uses owned Uvicorn processes in the original serving environment. No new dependency, hosted monitoring or AWS resource.

## Frozen release gate

Reuse milestone 7's recorded June evaluation and benchmark without retraining or another accuracy evaluation. Candidate: selected seed-42 medium-regularized MLP. Comparator: April-fitted histogram gradient boosting on the same June sample. Require candidate MAE strictly below comparator MAE, P90 error no worse, and worst repeated single/batch p95 latency no more than 2x the comparator for each batch size. Verify evidence and candidate artifact hashes before evaluating these rules. Non-finite or missing measurements fail closed. These results are already observed: this is release-policy enforcement, not a new blind model experiment. The candidate is expected to fail; it must never be activated.

## Two verified service releases

Both releases reuse the original January-fit model `e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24` and original inference implementation. Release A has four outstanding-request slots; release B has two. This is a configuration release and artifact-recovery demonstration, not a model upgrade or a capacity comparison. Both must pass readiness, release/config identity and exact saved-example prediction checks before the fault. Keep the original artifact untouched. Release manifests identify model/preprocessing code, runtime/dependency identities, existing MLflow run and configuration. The assistant is not deployed in this scenario.

## One historical replay and one fault

Use the first ten rows ordered by pickup timestamp and source row from the existing February sample `data/runs/3880b0ad3a3891cc/validation.parquet`, after verifying its recorded checksum. Keep request rows and individual predictions in ignored local artifacts; publish only counts, identities and aggregate results. This is historical traffic simulation, not a new accuracy test or production load test.

Run these ten requests sequentially on verified release B. Stop only the owned B process, flip one byte in its disposable runtime model copy (never a pristine release or original artifact), and restart on the same loopback port. The service should stay live but fail readiness and predictions. Alert exactly once after two consecutive replayed prediction responses with HTTP 5xx and readiness HTTP 503. A local structured JSON alert is sufficient. Stop fault-phase replay immediately after the alert; no second fault scenario.

Rollback automatically in the demo driver to the pristine previously verified release A, using a new disposable instance on the same endpoint. Require readiness 200, A's release identity, original model hash, four request slots, exact saved-example predictions and exact replay predictions for the ten historical requests. Record elapsed recovery time as one workstation observation, not an SLA. The rejected candidate is never served. Stop all demo-owned processes afterward; unrelated user servers remain untouched.

## Finish line

One rejected candidate, one historical replay scenario, one corrupted-artifact fault, one alert, one rollback; all identity/prediction checks pass. Preserve the plan hash before running, release manifests, evaluation/rejection, phase counts, alert, rollback, test and compatibility evidence. Refuse to overwrite a demonstration run; failures remain recorded. Unit tests may use synthetic fixtures to test release validation and alert boundaries; they do not expand operational scenarios.

Update README, milestone status, progress JSON and the living PDF, then visually inspect every page. Stop after this milestone. No dashboards, new fault campaigns, retraining, external notifications, cloud deployment or portfolio publishing.
