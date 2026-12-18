from pathlib import Path

import duckdb
import pytest

from triptime.data import literal


@pytest.fixture
def connection():
    with duckdb.connect() as database:
        yield database


@pytest.fixture
def source_factory(connection, tmp_path):
    def create(rows, name="source.parquet") -> Path:
        connection.execute("""CREATE OR REPLACE TABLE fixture (
            tpep_pickup_datetime TIMESTAMP, tpep_dropoff_datetime TIMESTAMP,
            PULocationID INTEGER, DOLocationID INTEGER, trip_distance DOUBLE, fare_amount DOUBLE
        )""")
        connection.executemany("INSERT INTO fixture VALUES (?, ?, ?, ?, ?, ?)", rows)
        path = tmp_path / name
        connection.execute(f"COPY fixture TO {literal(path)} (FORMAT PARQUET)")
        return path
    return create
