# Milestone 7: bounded PyTorch experiment

Completed December 22, 2026 (local date).

## Decision

Retain boosting. The selected neural model does not meet every predefined proposal gate.

June MAE: neural **4.467 min**, refitted boosting **4.395 min**. Neural MAE changed by +1.6% relative to boosting. The original January-trained API artifact is unchanged.

## Capability and roadmap fit

Built a CPU PyTorch regression training loop with zone embeddings, autograd/Adam, early stopping, deterministic seeds and portable checkpoints. This maps to roadmap Stage 4, reuses Stage 2 evaluation, prior DuckDB/SQL skills, and existing Stage 7 MLflow/testing practices. No additional data-engineering curriculum or cloud service was introduced.

## Frozen protocol and access order

The user confirmed no prior exploration outside this workspace. The April-May-June protocol and implementation were fixed before April access; the April preparation record captures their hashes. A 10,000-row April-only two-epoch pilot fixed the common 50-epoch ceiling before May access. Four configurations, two seeds each; 30 minutes per run and four hours total maximum. All eight runs completed within limits. No extra configurations were tried.

Selection sealed: `2026-12-23T01:57:49.199316+00:00`. June access began: `2026-12-23T01:58:19.777264+00:00`. Selection used mean May MAE across seeds, then parameter count and name for ties; the primary neural checkpoint always uses seed 42. Weights and vocabularies use April only. June was evaluated once after selection; it is now observed and cannot be reused for tuning.

| Split | Raw rows | Accepted | Sample |
| --- | --- | --- | --- |
| April training | 3,514,289 | 3,437,704 | 100,000 |
| May validation | 3,723,833 | 3,639,315 | 100,000 |
| June final test | 3,539,193 | 3,457,473 | 100,000 |

Existing quality rules and deterministic sampling seed 42 are unchanged. Four semantic inputs: pickup zone, destination zone, departure hour and weekday. The comparison refits the original boosted recipe on April, so training rows/features are shared. The original March results are historical evidence, not a direct benchmark against June.

## May validation and learning curves

| Candidate | May MAE (min) | Best epoch | Epochs run | Fit seconds |
| --- | --- | --- | --- | --- |
| global_median | 9.2504 | n/a | n/a | 0.8 |
| hist_gradient_boosting_31 | 4.5236 | n/a | n/a | 4.5 |
| mlp_medium_regularized_seed42 | 4.5889 | 49 | 50 | 94.1 |
| mlp_medium_regularized_seed43 | 4.5836 | 50 | 50 | 98.9 |
| mlp_medium_seed42 | 4.6611 | 50 | 50 | 71.2 |
| mlp_medium_seed43 | 4.6092 | 50 | 50 | 70.9 |
| mlp_small_regularized_seed42 | 5.2026 | 50 | 50 | 64.6 |
| mlp_small_regularized_seed43 | 5.1397 | 50 | 50 | 65.6 |
| mlp_small_seed42 | 5.0020 | 50 | 50 | 47.3 |
| mlp_small_seed43 | 4.9988 | 50 | 50 | 62.9 |

Classical fit timing includes validation evaluation; neural fit timing includes training and epoch validation. These timings are descriptive, not a speed comparison gate.

| Configuration | Mean May MAE | Parameters |
| --- | --- | --- |
| mlp_medium_regularized | 4.5863 | 20481 |
| mlp_medium | 4.6351 | 20481 |
| mlp_small | 5.0004 | 7169 |
| mlp_small_regularized | 5.1711 | 7169 |

Selected configuration: **mlp_medium_regularized**, fixed seed **42**. No refit on May.

![Training and validation learning curves](learning-curves.png)

Solid curves are May MAE; dashed curves are training MAE accumulated during weight updates with dropout active where configured. They are not identical measurement conditions. The minimum actual validation MAE checkpoint is restored; a 0.001-minute improvement threshold governs five-epoch patience.

## Frozen June comparison

| Model | MAE (min) | Median AE (min) | P90 AE (min) |
| --- | --- | --- | --- |
| global_median | 8.973 | 5.900 | 19.883 |
| hist_gradient_boosting_31 | 4.395 | 2.748 | 9.491 |
| neural | 4.467 | 2.861 | 9.560 |

### Route frequency slices

| Model | April route group | June rows | MAE (min) |
| --- | --- | --- | --- |
| global_median | frequent_20_plus | 75510 | 7.648 |
| global_median | rare_1_to_19 | 21042 | 11.702 |
| global_median | unseen | 3448 | 21.324 |
| hist_gradient_boosting_31 | frequent_20_plus | 75510 | 3.734 |
| hist_gradient_boosting_31 | rare_1_to_19 | 21042 | 5.348 |
| hist_gradient_boosting_31 | unseen | 3448 | 13.062 |
| neural | frequent_20_plus | 75510 | 3.859 |
| neural | rare_1_to_19 | 21042 | 5.371 |
| neural | unseen | 3448 | 12.259 |

### Individual-zone coverage

| Model | April zone coverage | June rows | MAE (min) |
| --- | --- | --- | --- |
| global_median | known_zones | 99978 | 8.971 |
| global_median | at_least_one_unseen_zone | 22 | 18.543 |
| hist_gradient_boosting_31 | known_zones | 99978 | 4.392 |
| hist_gradient_boosting_31 | at_least_one_unseen_zone | 22 | 19.303 |
| neural | known_zones | 99978 | 4.464 |
| neural | at_least_one_unseen_zone | 22 | 18.190 |

An unseen route is a new pickup/destination combination; an unseen individual zone lacks a training vocabulary entry. These are different cases. Full departure-hour metrics and slice P90/median errors are retained in test.json; small slices are descriptive and uncertain.

## Direct CPU inference and artifact size

| Model | Batch size | p50 range (ms) | p95 range (ms) |
| --- | --- | --- | --- |
| global_median | 1 | 13.325-15.577 | 18.141-33.288 |
| global_median | 32 | 8.604-11.736 | 12.874-14.385 |
| hist_gradient_boosting_31 | 1 | 21.679-28.579 | 30.322-38.536 |
| hist_gradient_boosting_31 | 32 | 22.756-27.345 | 27.850-51.847 |
| neural | 1 | 9.960-14.440 | 12.939-21.617 |
| neural | 32 | 15.110-16.551 | 19.738-25.685 |

Three repetitions per workload, 10 warmups and 100 measured calls each. Fixed April requests, two threads, preprocessing plus inference; ranges are not confidence intervals. The gate uses the worst p95 repetition at both sizes. This is not the previous HTTP benchmark or a production capacity estimate.

Machine: Windows-11-10.0.26300-SP0; AMD64 Family 23 Model 96 Stepping 1, AuthenticAMD.

| Artifact | Bytes |
| --- | --- |
| global_median.joblib | 890 |
| hist_gradient_boosting_31.joblib | 829426 |
| mlp_medium_regularized_seed42.pt | 169153 |
| mlp_medium_regularized_seed43.pt | 169153 |
| mlp_medium_seed42.pt | 168921 |
| mlp_medium_seed43.pt | 168921 |
| mlp_small_regularized_seed42.pt | 62643 |
| mlp_small_regularized_seed43.pt | 62643 |
| mlp_small_seed42.pt | 62411 |
| mlp_small_seed43.pt | 62411 |

Checkpoint sizes include preprocessing metadata. They exclude the installed runtime; compare sizes cautiously because serialization formats differ.

## Predefined gates

| Gate | Result |
| --- | --- |
| latency_within_2x | PASS |
| mae_improves | FAIL |
| p90_no_worse | FAIL |

All contract checks must also pass. A gate failure is a valid experiment outcome; it does not trigger more tuning. This comparison is not milestone 10's release/rollback demonstration.

## Verification and tracking

Core serving environment: **52 passed, 1 skipped**. Isolated PyTorch environment: **58 passed, 0 skipped**. Ruff passed. Tests cover training-only vocabulary, unknown valid zones, invalid input, deterministic fitting, positive finite output, reload/single-batch parity, timeout rejection and staged holdout access. The original API regression tests remain included. One upstream test-client deprecation warning remains.

Verified 13 finished MLflow runs: ten validation comparisons and three final-test records. Parameters, data/source identities, epoch metrics and checkpoints remain in separate local tracking. The selected checkpoint downloaded from MLflow matches its frozen local checksum. Completed stage reuse verified all provenance and output hashes.

The original serving artifact checksum and saved example predictions still match. No API replacement, cloud deployment, model publication or new hosted CI run is claimed for this milestone.

## Limitations and learning review

Results cover samples of accepted April-June 2024 trips lasting 1-120 minutes, not all trips, all seasons or live traffic. Historical drop-off zone proxies intended destination; actual distance/fare/drop-off time are excluded. Unknown-zone groups can be very small. CPU determinism was checked in this Windows environment; cross-platform PyTorch reproducibility is not established. Neural tests are optional and skipped by core CI without PyTorch.

8 of eight runs reached the fixed 50-epoch ceiling. This is a bounded comparison of the declared recipes, not proof that all neural architectures or longer training would lose. The ceiling is not increased after observing validation or test results.

The learning walkthrough covers tensor shapes, embedding lookup, forward/loss/backward/update, train/eval behavior and the model decision. The owner should work through it before milestone 8; engineering completion does not claim that the owner has demonstrated mastery.

## Reproduce and inspect

See [workflow and learning guide](../../docs/pytorch-workflow.md), [frozen protocol](../../docs/pytorch-experiment-plan.md), and [bounded extension scope](../../docs/extension-scope.md). `scripts/build_pytorch_report.py` renders these aggregate results without training. `manifest.json` checksums this evidence snapshot. Raw trips, model binaries and tracking databases stay local and ignored by Git.
