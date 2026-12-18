import pytest

from triptime.data import literal, prepare
from triptime.pipeline import Config


def test_quality_counts_duration_and_boundaries(connection, source_factory, tmp_path):
    source = source_factory([
        ("2024-01-01 00:00:00", "2024-01-01 00:01:30", 1, 2, 9999, 9999),
        (None, "2024-01-01 00:10:00", 1, 2, 1, 1),
        ("2024-02-01 00:00:00", "2024-02-01 00:10:00", 1, 2, 1, 1),
        ("2024-01-31 23:55:00", "2024-02-01 00:05:00", 1, 2, 1, 1),
        ("2024-01-01 00:00:00", "2024-01-01 00:10:00", 264, 2, 1, 1),
        ("2024-01-01 00:10:00", "2024-01-01 00:00:00", 1, 2, 1, 1),
        ("2024-01-01 00:00:00", "2024-01-01 00:00:59", 1, 2, 1, 1),
        ("2024-01-01 00:00:00", "2024-01-01 02:00:00", 1, 2, 1, 1),
        ("2024-01-01 00:00:00", "2024-01-01 02:00:01", 1, 2, 1, 1),
    ])
    output = tmp_path / "sample.parquet"
    result = prepare(connection, source, "2024-01", output, 100, 42)
    assert result["quality_counts"] == {
        "accepted": 2, "missing_timestamp": 1, "outside_pickup_month": 1,
        "label_after_split_boundary": 1, "invalid_zone": 1, "duration_out_of_scope": 3,
    }
    cursor = connection.execute(f"SELECT * FROM read_parquet({literal(output)}) ORDER BY source_row")
    names = [column[0] for column in cursor.description]
    rows = cursor.fetchall()
    assert rows[0][-1] == 1.5
    assert rows[0][4:6] == (0, 1)  # midnight, Monday
    assert not {"trip_distance", "fare_amount", "dropoff_at"} & set(names)
    assert result["raw_rows"] == sum(result["quality_counts"].values()) == 9


def test_dst_transition_dates_are_excluded(connection, source_factory, tmp_path):
    source = source_factory([
        ("2024-03-10 01:55:00", "2024-03-10 03:05:00", 1, 2, 1, 1),
        ("2024-03-09 23:55:00", "2024-03-10 00:05:00", 1, 2, 1, 1),
        ("2024-03-11 01:55:00", "2024-03-11 02:05:00", 1, 2, 1, 1),
    ])
    result = prepare(connection, source, "2024-03", tmp_path / "dst.parquet", 100, 42)
    assert result["quality_counts"] == {"accepted": 1, "dst_transition_date": 2}


def test_sampling_is_repeatable_and_seeded(connection, source_factory, tmp_path):
    source = source_factory([("2024-01-01 00:00:00", "2024-01-01 00:10:00", 1, 2, i, i) for i in range(100)])
    samples = []
    for i, seed in enumerate((42, 42, 43)):
        path = tmp_path / f"sample{i}.parquet"
        prepare(connection, source, "2024-01", path, 10, seed)
        samples.append(connection.execute(f"SELECT source_row FROM read_parquet({literal(path)})").fetchall())
    assert samples[0] == samples[1]
    assert samples[0] != samples[2]
    assert len(set(samples[0])) == 10


def test_missing_schema_fails(connection, tmp_path):
    source = tmp_path / "bad.parquet"
    connection.execute(f"COPY (SELECT 1 AS wrong_column) TO {literal(source)} (FORMAT PARQUET)")
    with pytest.raises(ValueError, match="Schema mismatch"):
        prepare(connection, source, "2024-01", tmp_path / "out.parquet", 10, 42)


def test_no_accepted_records_fails(connection, source_factory, tmp_path):
    source = source_factory([("2024-01-01", "2024-01-01", 1, 2, 1, 1)])
    with pytest.raises(ValueError, match="No valid records"):
        prepare(connection, source, "2024-01", tmp_path / "empty.parquet", 10, 42)


@pytest.mark.parametrize("config", [Config("2024-02", "2024-01"), Config("2024-01", "2024-01"), Config(sample_size=0)])
def test_invalid_split_config(config):
    with pytest.raises(ValueError):
        config.validate()
