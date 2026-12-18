"""SQL validation, chronological partitioning, and deterministic sampling."""

from calendar import monthcalendar, SUNDAY
from datetime import date
from pathlib import Path

import duckdb

REQUIRED = {
    "tpep_pickup_datetime": "timestamp",
    "tpep_dropoff_datetime": "timestamp",
    "PULocationID": "integer",
    "DOLocationID": "integer",
}
FEATURE_COLUMNS = ("pickup_zone", "dropoff_zone", "departure_hour", "departure_weekday")


def literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def month_bounds(month: str) -> tuple[date, date]:
    start = date.fromisoformat(month + "-01")
    if start.year < 2007:
        raise ValueError("Only 2007+ US daylight-saving rules are supported")
    end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, end


def dst_dates(year: int) -> tuple[date, date]:
    march = [week[SUNDAY] for week in monthcalendar(year, 3) if week[SUNDAY]]
    november = [week[SUNDAY] for week in monthcalendar(year, 11) if week[SUNDAY]]
    return date(year, 3, march[1]), date(year, 11, november[0])


def prepare(
    connection: duckdb.DuckDBPyConnection,
    source: Path,
    month: str,
    destination: Path,
    sample_size: int,
    seed: int,
) -> dict:
    """Write a bounded sample and return exclusive quality counts for all raw rows."""
    if sample_size < 1:
        raise ValueError("sample_size must be positive")
    start, end = month_bounds(month)
    schema = connection.execute(
        f"DESCRIBE SELECT * FROM read_parquet({literal(source)})"
    ).fetchall()
    types = {row[0]: row[1] for row in schema}
    integers = {"TINYINT", "SMALLINT", "INTEGER", "BIGINT", "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT"}
    timestamps = {"TIMESTAMP", "TIMESTAMP_MS", "TIMESTAMP_NS", "TIMESTAMP_S"}
    for field, kind in REQUIRED.items():
        allowed = timestamps if kind == "timestamp" else integers
        if types.get(field) not in allowed:
            raise ValueError(f"Schema mismatch for {field}: {types.get(field)!r}; expected {kind}")
    transitions = ", ".join(literal(day.isoformat()) for day in dst_dates(start.year))
    connection.execute(f"""
        CREATE OR REPLACE TEMP TABLE classified AS
        WITH projected AS (
            SELECT file_row_number AS source_row,
                   tpep_pickup_datetime AS pickup_at,
                   tpep_dropoff_datetime AS dropoff_at,
                   PULocationID AS pickup_zone, DOLocationID AS dropoff_zone,
                   epoch(tpep_dropoff_datetime - tpep_pickup_datetime) / 60.0 AS duration_minutes
            FROM read_parquet({literal(source)}, file_row_number=true)
        )
        SELECT *, CASE
            WHEN pickup_at IS NULL OR dropoff_at IS NULL THEN 'missing_timestamp'
            WHEN pickup_at < TIMESTAMP '{start}' OR pickup_at >= TIMESTAMP '{end}' THEN 'outside_pickup_month'
            WHEN dropoff_at >= TIMESTAMP '{end}' THEN 'label_after_split_boundary'
            WHEN CAST(pickup_at AS DATE) IN ({transitions})
              OR CAST(dropoff_at AS DATE) IN ({transitions}) THEN 'dst_transition_date'
            WHEN pickup_zone IS NULL OR dropoff_zone IS NULL
              OR pickup_zone NOT BETWEEN 1 AND 263
              OR dropoff_zone NOT BETWEEN 1 AND 263 THEN 'invalid_zone'
            WHEN duration_minutes < 1 OR duration_minutes > 120 THEN 'duration_out_of_scope'
            ELSE 'accepted'
        END AS quality_reason
        FROM projected
    """)
    counts = dict(connection.execute(
        "SELECT quality_reason, count(*) FROM classified GROUP BY quality_reason ORDER BY quality_reason"
    ).fetchall())
    if counts.get("accepted", 0) == 0:
        raise ValueError(f"No valid records for {month}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    connection.execute(f"""
        COPY (
            SELECT source_row, pickup_at, pickup_zone, dropoff_zone,
                   hour(pickup_at)::INTEGER AS departure_hour,
                   isodow(pickup_at)::INTEGER AS departure_weekday,
                   duration_minutes
            FROM classified WHERE quality_reason = 'accepted'
            ORDER BY md5({literal(str(seed) + ':')} || source_row::VARCHAR), source_row
            LIMIT {int(sample_size)}
        ) TO {literal(destination)} (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    connection.execute("DROP TABLE classified")
    return {
        "month": month, "pickup_start_inclusive": start.isoformat(),
        "pickup_end_exclusive": end.isoformat(), "label_available_before": end.isoformat(),
        "raw_rows": sum(counts.values()), "quality_counts": counts,
        "accepted_fraction": counts["accepted"] / sum(counts.values()),
        "sample_rows": min(sample_size, counts["accepted"]),
        "schema": types,
    }
