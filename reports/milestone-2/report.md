# Milestone 2: validation comparison

Selected by February MAE: **hist_gradient_boosting_31**.

All candidates were fitted on January only. No March data was used for selection.

| Candidate | MAE (min) | Median AE | P90 AE |
|---|---:|---:|---:|
| global_median | 7.890 | 5.250 | 17.618 |
| route_time_median | 4.691 | 2.800 | 10.325 |
| hist_gradient_boosting_15 | 3.983 | 2.564 | 8.482 |
| hist_gradient_boosting_31 | 3.816 | 2.463 | 8.068 |

## Route slices

| Candidate | Route frequency in January sample | Rows | MAE (min) |
|---|---|---:|---:|
| global_median | frequent_20_plus | 77,789 | 6.620 |
| global_median | rare_1_to_19 | 19,379 | 10.965 |
| global_median | unseen | 2,832 | 21.750 |
| route_time_median | frequent_20_plus | 77,789 | 3.571 |
| route_time_median | rare_1_to_19 | 19,379 | 7.027 |
| route_time_median | unseen | 2,832 | 19.493 |
| hist_gradient_boosting_15 | frequent_20_plus | 77,789 | 3.354 |
| hist_gradient_boosting_15 | rare_1_to_19 | 19,379 | 5.081 |
| hist_gradient_boosting_15 | unseen | 2,832 | 13.738 |
| hist_gradient_boosting_31 | frequent_20_plus | 77,789 | 3.245 |
| hist_gradient_boosting_31 | rare_1_to_19 | 19,379 | 4.736 |
| hist_gradient_boosting_31 | unseen | 2,832 | 13.202 |

Detailed hourly metrics, fallback usage, model parameters, and MLflow run IDs are in validation.json and selection.json. Training times are local execution measurements, not serving latency benchmarks.

These results cover accepted 1-120 minute trips and known zone IDs; excluded trips and DST transition dates are outside the measured scope.

## Frozen March test

The January-fitted winner was selected on February and frozen before March was downloaded. It was not refitted on February.

| Model | MAE (min) | Median AE | P90 AE |
|---|---:|---:|---:|
| hist_gradient_boosting_31 | 4.118 | 2.560 | 8.947 |
| global_median | 8.365 | 5.350 | 19.083 |

MAE reduction against the March global baseline: **50.8%**.

March coverage: 3,582,628 raw rows, 3,402,092 accepted (94.96%), and 100,000 sampled for evaluation.

| Quality classification | Rows |
|---|---:|
| accepted | 3,402,092 |
| dst_transition_date | 106,527 |
| duration_out_of_scope | 39,079 |
| invalid_zone | 34,278 |
| label_after_split_boundary | 629 |
| outside_pickup_month | 23 |

### Selected-model route slices in March

| Route group | Rows | MAE (min) | P90 AE |
|---|---:|---:|---:|
| frequent_20_plus | 75,890 | 3.488 | 7.483 |
| rare_1_to_19 | 20,726 | 4.968 | 10.913 |
| unseen | 3,384 | 13.021 | 30.109 |

The increase from February to March error is an observed temporal difference; this experiment does not establish its cause. Unknown routes remain a weakness. The March 10 DST transition-date exclusion explains a large portion of the lower coverage.

Selection frozen: 2026-12-17T13:34:57.485214+00:00. Test evaluated: 2026-12-17T13:35:33.369493+00:00.

March is now an observed test set. Further tuning requires a new untouched holdout. No confidence interval, live traffic evaluation, cloud deployment, or serving latency result is claimed.

## Reproducibility evidence

29 automated tests passed. Saved-model predictions matched before/after serialization, CLI inference succeeded, and a real rerun reused the frozen experiment. Four validation runs and one final-test run were recorded in local MLflow. Model binaries and trip-level data remain Git-ignored. Snapshot manifests preserve original hashes and run IDs; referenced local binaries are deliberately absent here.
