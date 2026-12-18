# TripTime model card - milestone 2

## Identity and intended use

Selected model: `hist_gradient_boosting_31`, a scikit-learn histogram gradient-boosted regressor with absolute-error loss. Artifact SHA-256: `e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24`. Local experiment: `213cefaae46efd68`.

This is an offline portfolio prototype for estimating taxi trip duration. It is not yet a production routing, dispatch, or guaranteed arrival-time system. The model estimates metered duration, not passenger waiting time. Zone-level endpoints do not identify exact street addresses.

## Training and inputs

Training: 100,000 accepted January 2024 NYC TLC yellow taxi trips, sampled deterministically using seed 42. Validation: 100,000 February trips. Final test: 100,000 March trips, accessed only after selecting and freezing the January-fitted model. No refit on February.

Inputs are pickup_zone, dropoff_zone (the caller's intended destination), and pickup_at (NYC local timestamp). The saved pipeline computes departure hour/weekday and encodes zone categories. It ignores extra columns and excludes actual trip distance, fare, drop-off time, and duration labels from the feature set. Historical drop-off zones stand in for intended destinations, which is an imperfect proxy.

The route/time median alternative uses a 3-hour bucket and minimum five observations, with fallback from route/time to route to pickup zone to global median. The selected boosted model instead uses learned category splits; unseen zone categories follow the estimator's missing-category behavior, not the route baseline's fallback chain.

## Evaluation

| Metric | February validation | March final test |
|---|---:|---:|
| MAE, minutes | 3.816 | 4.118 |
| Median absolute error, minutes | 2.463 | 2.560 |
| P90 absolute error, minutes | 8.068 | 8.947 |

The March global-median baseline MAE was 8.365 minutes: a 50.8% relative reduction. March selected-model MAE was 3.488 minutes on frequent routes, 4.968 on rare routes, and 13.021 on routes unseen in the January sample. On unseen routes, the P90 absolute error was 30.109 minutes. These group definitions refer to training-sample frequency, not city-wide demand.

## Limits and exclusions

- Evaluations retain known zone IDs 1-263 and observed durations of 1-120 minutes. Actual duration is unknown at request time, so measured accuracy is conditional on a target-based scope restriction.
- Naive timestamps cannot reliably disambiguate DST transition hours. The pipeline conservatively excludes entire transition dates at either trip endpoint, and inference rejects departures on those dates. March retained 94.96% of raw records; 106,527 records were attributed to the DST exclusion.
- Data covers only three consecutive 2024 months. It does not establish year-round or present-day accuracy. The increase in March error is not a causal diagnosis of drift.
- No live traffic, weather, road network, precise address, or recent-trip feature is used. Unfamiliar and sparse routes remain weak areas.
- No calibrated uncertainty interval, subgroup fairness study, production load test, or model monitoring has been completed. Milestone 3 adds a local HTTP benchmark and tested API; these are not production load-test results.
- March has now been evaluated. Future model selection must use a new untouched final holdout.

## Reproduction and ownership

See [model workflow](model-workflow.md), [predeclared experiment plan](model-plan.md), and [aggregate evidence](../reports/milestone-2/report.md). Model binaries include preprocessing and are logged as MLflow artifacts; source snapshots, data manifests, dependency pins, parameters, and code hashes accompany them. Local joblib artifacts must be trusted before loading. This milestone does not include a model registry or production release.

Data is supplied through the [NYC TLC trip-record page](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page); original vendor accuracy limitations and [data decisions](data-decisions.md) apply. TripTime is independent of NYC/TLC.

## Serving status after milestone 3

The identical frozen model is now available through a local FastAPI service; its weights and feature pipeline have not changed. The API validates requests more strictly, exposes the model hash, rejects unsupported inputs, and reports readiness failures explicitly. See [API documentation](api.md) and [local benchmark evidence](../reports/milestone-3/report.md). There is still no public deployment, authentication, or live traffic integration.
