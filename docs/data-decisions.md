# Milestone 1: data and evaluation decisions

## Source and attribution

NYC Taxi and Limousine Commission (TLC), yellow taxi trip records, January and February 2024. Accessed December 17, 2026 through the official [trip-record page](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Download URLs and SHA-256 checksums are saved in each run manifest. The [yellow taxi dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) defines meter engagement/disengagement timestamps and pickup/drop-off zones; its current revision also contains fields absent from these older files.

The TLC states that vendors supplied the data and does not warrant its accuracy. See the source page and [NYC terms of use](https://www.nyc.gov/main/terms-of-use) for applicable notices and conditions. We do not assert a blanket public-domain or CC license. This repository contains code and aggregate results; raw and processed trip-level data stay local and are not redistributed. TripTime is independent of the TLC and City of New York.

## Prediction and target

Predict duration in minutes from pickup zone, caller-supplied destination zone, departure hour, and ISO weekday (Monday=1). Historical drop-off zone is a proxy for the caller's intended destination; the data cannot establish whether riders changed their destination. The global baseline uses no input features and predicts the median training duration.

`duration_minutes` is strictly a label. `source_row` and `pickup_at` are lineage/split metadata. The feature allowlist is `FEATURE_COLUMNS` in `data.py`. Downstream models must select that list rather than treating every numeric column as a feature. Fare, actual distance, and drop-off timestamp are never retained as candidate features.

## Frozen initial filters

Apply these rules in order; each rejected row is counted under only its first failure:

1. Reject missing pickup or drop-off timestamps.
2. Reject pickups outside the named file's calendar month (start inclusive, next month exclusive).
3. Reject drop-offs at or beyond the next month boundary so training labels are available at the split point.
4. Reject trips with either endpoint on a NYC daylight-saving transition date. Naive local timestamps lack enough information to reliably resolve transition-hour ambiguity. Excluding whole transition dates is intentionally conservative. Only 2007+ US rules are supported. January/February 2024 have no such dates.
5. Reject null zone IDs or IDs outside 1–263. IDs 264/265 are not treated as usable geographic destinations. Zone 1 (Newark) remains included; this is a TLC-zone service, not a strict city-boundary filter.
6. Restrict the target population to trips lasting 1–120 minutes inclusive. Trips outside this window are out of this initial model's scope, not proven erroneous.

The target-based duration filter narrows reported performance: at request time we cannot know whether a real trip will be outside this window. Metrics are conditional on this scope and are not all-trip accuracy claims. Filters were selected before inspecting baseline metrics. Future scope changes require a separately identified experiment.

There is no reliable trip identifier in the selected fields. We retain source records, including equal-looking records that may represent distinct trips. The immutable source checksum plus physical row number provides lineage; it does not prove real-world uniqueness. Reruns replace neither sources nor prior runs and do not append duplicate data.

## Sampling and split policy

Validate the complete file first. Rank accepted rows by `MD5(seed:physical_source_row)` with the row number as a tie-break, and take at most 100,000 per month with seed 42. This is deterministic for fixed source bytes and independent of parallel scan order. Sampling is for local development; no claim is made that every route is represented. Reproducibility includes pinned DuckDB and recorded Python versions.

Train on January and evaluate on February. Fit the median and route-frequency groups using January only. Rare routes have 1–19 occurrences in the training sample; frequent routes have at least 20; unseen routes have none. The group definition is descriptive, not a tuned prediction rule. March was reserved at milestone 1 and is not downloaded by the default baseline command. At milestone 2 it was evaluated through the separate frozen-model test command; it is now an observed holdout.

## Failure handling and reproducibility

Downloads stream to temporary files, retry transient failures up to three times, and validate content length when present. Source receipts contain URLs, byte counts, and SHA-256 hashes. Cached bytes are rehashed before use. Incomplete or changed caches fail explicitly. These hashes detect changes relative to the first download; they are not publisher-provided authenticity checks. To adopt a revised source, preserve the old run and use a separate data directory.

The pipeline rejects incompatible required-column types instead of silently converting bad data. A workspace lock prevents concurrent writers. Derived files are staged and published together after successful evaluation. The run ID depends on source hashes, configuration, code fingerprint, and runtime versions. Repeating the same run verifies output checksums and reuses it. A crash may leave a stale lock; check that no pipeline is running before removing that specific lock file.

Tests use synthetic local Parquet files and mocked HTTP responses. They cover filtering, duration precision, split leakage, DST dates, sampling stability, training-only fitting, download retries, cache tampering, and whole-pipeline reuse. Pytest temporary files live under `.pytest_cache/tmp` because the machine's shared pytest temp directory was not writable.
