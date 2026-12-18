"""Evaluate predictions consistently across models and chronological splits."""

import duckdb
import numpy as np
import pandas as pd

from triptime.data import literal


def read_sample(path):
    with duckdb.connect() as connection:
        return connection.execute(f"SELECT * FROM read_parquet({literal(path)}) ORDER BY source_row").df()


def metrics(y, predictions):
    y, predictions = np.asarray(y, dtype=float), np.asarray(predictions, dtype=float)
    if y.shape != predictions.shape or not len(y) or not np.isfinite(predictions).all():
        raise ValueError("Predictions must be finite and match non-empty labels")
    errors = np.abs(y - predictions)
    return {"rows": len(y), "mae_minutes": float(errors.mean()),
            "median_absolute_error_minutes": float(np.median(errors)),
            "p90_absolute_error_minutes": float(np.quantile(errors, .9))}


def evaluate_predictions(training, sample, predictions):
    counts = training.groupby(["pickup_zone", "dropoff_zone"]).size().to_dict()
    frequency = np.asarray([counts.get(pair, 0) for pair in sample[["pickup_zone", "dropoff_zone"]].itertuples(index=False, name=None)])
    groups = np.where(frequency == 0, "unseen", np.where(frequency < 20, "rare_1_to_19", "frequent_20_plus"))
    hours = pd.to_datetime(sample["pickup_at"]).dt.hour.to_numpy()
    y = sample["duration_minutes"].to_numpy()
    predictions = np.asarray(predictions)
    return {
        "overall": metrics(y, predictions),
        "by_training_route_frequency": [{"route_frequency": label, **metrics(y[groups == label], predictions[groups == label])} for label in sorted(set(groups))],
        "by_departure_hour": [{"departure_hour": int(hour), **metrics(y[hours == hour], predictions[hours == hour])} for hour in sorted(set(hours))],
    }


def choose_winner(results):
    return min(results, key=lambda name: (results[name]["overall"]["mae_minutes"], name))
