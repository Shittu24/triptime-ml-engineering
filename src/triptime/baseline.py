"""Fit the global median on training data; score future data and useful slices."""

from pathlib import Path

import duckdb

from triptime.data import literal


def records(connection: duckdb.DuckDBPyConnection, query: str) -> list[dict]:
    cursor = connection.execute(query)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def evaluate(connection: duckdb.DuckDBPyConnection, training: Path, validation: Path) -> dict:
    connection.execute(f"CREATE OR REPLACE TEMP VIEW training AS SELECT * FROM read_parquet({literal(training)})")
    connection.execute(f"CREATE OR REPLACE TEMP VIEW validation AS SELECT * FROM read_parquet({literal(validation)})")
    median, count = connection.execute("SELECT median(duration_minutes), count(*) FROM training").fetchone()
    if not count or not connection.execute("SELECT count(*) FROM validation").fetchone()[0]:
        raise ValueError("Training and validation must both contain records")
    connection.execute(f"""
        CREATE OR REPLACE TEMP TABLE errors AS
        WITH routes AS (
            SELECT pickup_zone, dropoff_zone, count(*) AS training_route_count
            FROM training GROUP BY pickup_zone, dropoff_zone
        )
        SELECT v.*, abs(v.duration_minutes - {float(median)}) AS absolute_error,
               CASE WHEN r.training_route_count IS NULL THEN 'unseen'
                    WHEN r.training_route_count < 20 THEN 'rare_1_to_19'
                    ELSE 'frequent_20_plus' END AS route_frequency
        FROM validation v LEFT JOIN routes r USING (pickup_zone, dropoff_zone)
    """)
    metrics = """count(*) AS rows, avg(absolute_error) AS mae_minutes,
        median(absolute_error) AS median_absolute_error_minutes,
        quantile_cont(absolute_error, 0.9) AS p90_absolute_error_minutes"""
    report = {
        "model": "training_global_median", "prediction_minutes": median,
        "training_rows": count,
        "validation": records(connection, f"SELECT {metrics} FROM errors")[0],
        "by_departure_hour": records(connection, f"SELECT departure_hour, {metrics} FROM errors GROUP BY departure_hour ORDER BY departure_hour"),
        "by_training_route_frequency": records(connection, f"SELECT route_frequency, {metrics} FROM errors GROUP BY route_frequency ORDER BY route_frequency"),
    }
    connection.execute("DROP TABLE errors")
    return report


def markdown(report: dict, splits: dict) -> str:
    metrics = report["validation"]
    lines = ["# Baseline evaluation", "", "Model: training-set global median.", "",
             f"Constant prediction: **{report['prediction_minutes']:.3f} minutes**.", "",
             "| Validation metric | Minutes |", "|---|---:|"]
    for key in ("mae_minutes", "median_absolute_error_minutes", "p90_absolute_error_minutes"):
        lines.append(f"| {key} | {metrics[key]:.3f} |")
    lines += ["", "## Data coverage", "", "| Split | Raw rows | Accepted | Sampled |", "|---|---:|---:|---:|"]
    for name, split in splits.items():
        lines.append(f"| {name} ({split['month']}) | {split['raw_rows']:,} | {split['quality_counts']['accepted']:,} | {split['sample_rows']:,} |")
    lines += ["", "Quality counts are exclusive: a row is attributed to its first failing rule.", ""]
    for name, split in splits.items():
        lines.append(f"- {name}: " + ", ".join(f"{reason}={count:,}" for reason, count in split["quality_counts"].items()))
    for title, key, group in (("By departure hour", "by_departure_hour", "departure_hour"),
                              ("By route frequency in training sample", "by_training_route_frequency", "route_frequency")):
        lines += ["", f"## {title}", "", "| Group | Rows | MAE | Median AE | P90 AE |", "|---|---:|---:|---:|---:|"]
        for row in report[key]:
            lines.append(f"| {row[group]} | {row['rows']:,} | {row['mae_minutes']:.3f} | {row['median_absolute_error_minutes']:.3f} | {row['p90_absolute_error_minutes']:.3f} |")
    lines += ["", "## Limits", "", "Validation only; the final test month has not been evaluated. Metrics cover accepted trips lasting 1–120 minutes and known zone IDs. They do not describe excluded trips, live traffic, or year-round performance. Route frequencies use the training sample. No deployment or latency claim is made.", ""]
    return "\n".join(lines)
