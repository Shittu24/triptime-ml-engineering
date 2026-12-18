import pytest

from triptime.baseline import evaluate
from triptime.data import literal


def test_training_only_fit_and_route_counts(connection, tmp_path):
    training, validation = tmp_path / "train.parquet", tmp_path / "validation.parquet"
    connection.execute(f"""COPY (SELECT 1 AS pickup_zone, 2 AS dropoff_zone,
        12 AS departure_hour, duration_minutes FROM (VALUES (10.0), (20.0)) t(duration_minutes))
        TO {literal(training)} (FORMAT PARQUET)""")
    connection.execute(f"""COPY (SELECT * FROM (VALUES (1, 2, 12, 100.0), (3, 4, 13, 110.0))
        t(pickup_zone, dropoff_zone, departure_hour, duration_minutes))
        TO {literal(validation)} (FORMAT PARQUET)""")
    report = evaluate(connection, training, validation)
    assert report["prediction_minutes"] == 15.0
    assert report["validation"]["mae_minutes"] == 90.0
    assert report["validation"]["p90_absolute_error_minutes"] == pytest.approx(94.0)
    groups = {row["route_frequency"]: row["rows"] for row in report["by_training_route_frequency"]}
    assert groups == {"rare_1_to_19": 1, "unseen": 1}
