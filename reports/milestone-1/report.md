# Baseline evaluation

Model: training-set global median.

Constant prediction: **11.683 minutes**.

| Validation metric | Minutes |
|---|---:|
| mae_minutes | 7.890 |
| median_absolute_error_minutes | 5.250 |
| p90_absolute_error_minutes | 17.618 |

## Data coverage

| Split | Raw rows | Accepted | Sampled |
|---|---:|---:|---:|
| train (2024-01) | 2,964,624 | 2,897,905 | 100,000 |
| validation (2024-02) | 3,007,526 | 2,943,667 | 100,000 |

Quality counts are exclusive: a row is attributed to its first failing rule.

- train: accepted=2,897,905, duration_out_of_scope=34,591, invalid_zone=31,510, label_after_split_boundary=600, outside_pickup_month=18
- validation: accepted=2,943,667, duration_out_of_scope=33,632, invalid_zone=28,954, label_after_split_boundary=1,258, outside_pickup_month=15

## By departure hour

| Group | Rows | MAE | Median AE | P90 AE |
|---|---:|---:|---:|---:|
| 0 | 2,740 | 6.271 | 4.783 | 12.618 |
| 1 | 1,879 | 5.606 | 4.533 | 10.427 |
| 2 | 1,273 | 5.344 | 4.533 | 9.680 |
| 3 | 839 | 5.538 | 4.850 | 9.820 |
| 4 | 545 | 8.024 | 5.750 | 17.820 |
| 5 | 625 | 9.525 | 6.617 | 22.980 |
| 6 | 1,392 | 9.362 | 5.775 | 23.463 |
| 7 | 2,765 | 7.923 | 5.150 | 15.820 |
| 8 | 4,103 | 7.727 | 5.100 | 16.093 |
| 9 | 4,188 | 7.643 | 5.333 | 16.767 |
| 10 | 4,537 | 8.160 | 5.383 | 18.650 |
| 11 | 4,825 | 8.116 | 5.567 | 18.660 |
| 12 | 5,271 | 8.031 | 5.500 | 18.033 |
| 13 | 5,340 | 8.751 | 5.600 | 20.933 |
| 14 | 5,759 | 9.271 | 5.600 | 22.870 |
| 15 | 5,869 | 9.549 | 5.567 | 23.567 |
| 16 | 6,179 | 9.962 | 5.733 | 25.300 |
| 17 | 6,970 | 8.661 | 5.300 | 20.250 |
| 18 | 7,456 | 7.694 | 5.167 | 17.175 |
| 19 | 6,570 | 7.322 | 5.083 | 16.602 |
| 20 | 5,644 | 6.726 | 5.008 | 14.790 |
| 21 | 5,667 | 6.364 | 4.767 | 13.400 |
| 22 | 5,462 | 6.703 | 5.033 | 14.797 |
| 23 | 4,102 | 6.862 | 5.117 | 15.065 |

## By route frequency in training sample

| Group | Rows | MAE | Median AE | P90 AE |
|---|---:|---:|---:|---:|
| frequent_20_plus | 77,789 | 6.620 | 4.750 | 12.250 |
| rare_1_to_19 | 19,379 | 10.965 | 7.950 | 23.550 |
| unseen | 2,832 | 21.750 | 16.700 | 48.817 |

## Limits

Validation only; the final test month has not been evaluated. Metrics cover accepted trips lasting 1–120 minutes and known zone IDs. They do not describe excluded trips, live traffic, or year-round performance. Route frequencies use the training sample. No deployment or latency claim is made.
