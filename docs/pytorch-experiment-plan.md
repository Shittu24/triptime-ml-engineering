# Milestone 7A: PyTorch experiment protocol

Prepared December 22, 2026. Prior data-access confirmation received; runtime pilot remains. This protocol is frozen before new experiment data is accessed. Execution evidence and status are recorded separately.

## Question and preservation

Does a small embedding-based MLP offer a useful accuracy/latency tradeoff compared with TripTime's existing boosted-model recipe on a new chronological experiment? A negative result is acceptable. Preserve the original January-fit model, February selection and March test evidence. Do not modify data.py, features.py or models.py merely to accommodate the experiment: their bytes participate in the frozen service compatibility check.

## Data-access inventory and split proposal

Local inventory inspected: data/raw has January, February and March 2024 TLC Parquet files and receipts; existing run/holdout manifests also reference those months. All three months are observed. The inventory establishes only what is in this workspace, not prior access elsewhere. On December 22, 2026 the user confirmed no exploration outside this workspace. April-June are eligible for the new experiment; June remains sealed until selection.

Confirmed windows:

| Role | Pickup window (NYC local time) | Use |
|---|---|---|
| Training | 2024-04-01 inclusive to 2024-05-01 exclusive | All fitted parameters, vocabularies and baseline statistics |
| Validation | 2024-05-01 inclusive to 2024-06-01 exclusive | Early stopping and candidate selection |
| Final test | 2024-06-01 inclusive to 2024-07-01 exclusive | One frozen comparison after selection |

Do not download or inspect June until selection metadata and artifact checksums are recorded. If previous access disqualifies these windows, revise and freeze the dates before new data access. Do not choose dates by inspecting their predictive difficulty.

Reuse existing filters unchanged: required schema/timestamps, file-month pickup membership, drop-off before next-month boundary, exclusion of DST-transition dates, integer zone IDs 1-263, and durations 1-120 minutes. Retain quality counts and conditional-population limitations. Use at most 100,000 accepted trips per month, seed 42, existing deterministic source-row sampling. All candidates receive exactly the same rows and four semantic features. No train+validation refit before the test. Record source/output checksums and the protocol hash with each run.

## Feature contract

Request fields remain pickup_zone, dropoff_zone (intended destination proxy), and naive NYC-local pickup_at. Reuse TripFeatures to derive pickup_zone, dropoff_zone, departure_hour, departure_weekday. No distance, fare, drop-off timestamp, label, source-row ID, minute-of-hour or new external features.

For the MLP, fit separate pickup/destination vocabularies on training only, mapping unseen valid zones to index 0. Reserve a zero-vector, non-trainable unknown embedding; known zones use learned vectors. Scale hour as hour/23 and weekday as (weekday-1)/6 using fixed domain ranges, not dataset statistics. Concatenate embeddings and time values. Predict minutes using a Softplus output plus a small fixed positive epsilon; do not clip predictions using observed test labels. Reject invalid zones using the existing request contract. Distinguish an unseen route combination from an unseen individual zone.

## Bounded candidate matrix

Comparators: global training median and hist_gradient_boosting_31 using the existing recipe (150 iterations, absolute-error loss, learning rate 0.1, min leaf 30, L2 1, seed 42, categorical encoding, no random early-stopping holdout), both fitted on April. The original frozen model is historical context, not the sole comparator.

| Neural configuration | Embedding dimensions per zone | Hidden widths | Dropout |
|---|---|---|---|
| mlp_small | 8 | 64, 32 | 0.0 |
| mlp_small_regularized | 8 | 64, 32 | 0.1 |
| mlp_medium | 16 | 128, 64 | 0.0 |
| mlp_medium_regularized | 16 | 128, 64 | 0.1 |

ReLU hidden activations; MAE loss in minutes; Adam optimizer, learning rate 0.001, weight decay 0.0001; batches of 512; seeds 42 and 43. Use float64 model parameters/activations to support the fixed CPU prediction-parity tolerance; two native threads. Eight validation runs maximum, excluding a documented training-only timing pilot and reruns required to repair a correctness failure. No unreported extra search. Use deterministic CPU operations and bounded native threads.

Proposed maximum 50 epochs with validation patience 5 and minimum MAE improvement 0.001 minutes. Select the best checkpoint using validation MAE, taking the earliest epoch on an exact tie. Before viewing validation results, use a 10,000-row training-only, two-epoch pilot to assess runtime. Freeze a common epoch/runtime ceiling afterward, never above 50 epochs or 30 minutes per run; four hours maximum for the eight search runs. If infeasible, reduce the common ceiling before comparisons; do not give promising validation candidates extra compute. A timed-out/incomplete run is ineligible and recorded as such.

Choose the neural configuration with lowest mean validation MAE across both seeds; exact ties prefer fewer parameters, then configuration name. Both seed runs must complete. The primary neural artifact always uses seed 42 for the selected configuration; seed 43 reports sensitivity and is not an alternative chosen using test performance. Freeze this decision before June access.

## Final comparison and completion

Evaluate the frozen median, refitted boosting and selected seed-42 neural artifacts on the same June sample once. Report MAE, median AE, P90 AE, departure-hour errors and training-route groups (frequent >=20, rare 1-19, unseen 0); additionally report unseen individual zones. Preserve row counts for each slice. Do not tune after final-test inspection.

Measure artifact size and end-to-end preprocessing plus prediction latency for single and 32-trip batches, on the same CPU/thread settings and fixed input sequence: 10 warmups, 100 measured calls per workload, three repetitions. Report p50/p95 and hardware; use these comparative offline measurements, not the earlier HTTP benchmark, for model tradeoffs. No production capacity claim.

The serving default remains the original model throughout milestone 7. A neural model may be recommended for a later release only if it improves final MAE, has no worse overall P90 error, passes all contract/reload checks, and has the worst of three repetitions of single/batch p95 no more than twice the refitted boosting comparator on this workload. Report slice regressions even when the overall rule passes. Otherwise retain boosting and explain the result; no automatic promotion or further holdout tuning.

Required correctness evidence: finite positive predictions; same batch/single ordering and values; training-only vocabularies; valid unseen zones; invalid-input rejection; save/reload agreement with absolute tolerance 1e-5 minutes and zero relative tolerance on CPU; repeated same-seed predictions within that tolerance on the same environment; existing service regression suite still passing. Record deterministic-operation failures explicitly rather than silently disabling checks.

## Dependency and learning plan

Use a separate .venv-pytorch and separate experiment outputs. Keep the serving .venv, dependency locks and Docker image unchanged. Start from the same Python/numerical/scikit-learn/MLflow versions if compatible; check official PyTorch compatibility and pin an isolated CPU installation before implementation. Implementation uses Python 3.13.7 and PyTorch 2.16.0+cpu with float64 CPU computation; exact dependencies are pinned in requirements-pytorch.lock. Use python -E to exclude the unrelated global Spark PYTHONPATH. If versions conflict, document the decision rather than upgrading the frozen environment. Do not add torch to the core serving dependencies.

Roadmap mapping: PyTorch tensors/autograd/embeddings/training loops (Stage 4); scikit-learn and time-aware evaluation (Stage 2); existing DuckDB/SQL preparation (prior data-engineering skills); MLflow and tests (Stage 7). No new orchestration, cloud, vector database or tracking service.

Learning checkpoints: explain tensor shapes and embedding lookup; trace forward/loss/backward/optimizer steps; distinguish train/eval modes and overfitting; explain split leakage and unknown categories; reproduce one run; defend the selected model using evidence. The experiment is complete when these explanations, checks and reports are available, not when a neural model beats boosting.

## Next execution boundary

7A records the plan and workspace inventory. Next: resolve prior-access confirmation, prepare the isolated environment, implement synthetic correctness checks, obtain training data, and run the training-only timing pilot. Freeze the remaining runtime settings before validation comparison. Milestone 7 remains in progress until model/evaluation evidence exists.
