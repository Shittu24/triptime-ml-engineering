# Milestone 2 experiment plan

This plan is fixed before running model comparisons or reading March data.

- Use the milestone 1 January training sample and February validation sample, each with 100,000 accepted trips and seed 42. Preserve those samples and their checksums.
- Fit all candidates on January only. Do not refit on February before the March test, so the selected fitted artifact is exactly the one evaluated during selection.
- Compare four fixed candidates: global median; hierarchical route/time medians; histogram gradient boosting with 15 leaves; histogram gradient boosting with 31 leaves.
- Route/time baseline uses 3-hour blocks and requires at least 5 training observations per group. Fall back from route/block to route, then pickup zone, then global median.
- Boosting uses absolute-error loss, 150 iterations, learning rate 0.1, minimum 30 samples per leaf, L2 regularization 1, max_bins 255, random seed 42, and no random early-stopping holdout. Zone IDs are categorical. A train-fitted ordinal encoder groups infrequent zones if necessary to remain below the bin limit and maps unseen zones to missing categories. Weekday is categorical; hour is numeric.
- Select the smallest February MAE; break exact ties by model name. Report median/P90 absolute error and hour/route-frequency slices for every candidate. Do not change the grid in response to March results.
- Freeze the selected name, hyperparameters, validation results, input checksums, source-code fingerprint, dependency versions, model checksum, and completion timestamp before downloading March.
- Evaluate the frozen model and the original global median on a deterministic 100,000-row March sample using unchanged quality rules. Preserve the test report. Any later tuning treats March as already observed and requires a new untouched holdout.
- No latency, production traffic, or reliability claims are inferred from offline accuracy.

Training and inference use the same serialized feature transformer and model pipeline. The input contract is pickup_zone, dropoff_zone (intended destination), and pickup_at (timezone-naive NYC local timestamp). Extra columns are ignored by an explicit allowlist; labels never enter feature generation. Invalid zones and DST-transition dates fail validation rather than silently producing out-of-scope predictions.
