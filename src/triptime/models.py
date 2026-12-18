"""Fixed candidate models with explicit categorical and fallback behavior."""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder
from sklearn.utils.validation import check_is_fitted

from triptime.features import TripFeatures


class RouteMedian(RegressorMixin, BaseEstimator):
    def __init__(self, min_count=5, block_hours=3):
        self.min_count = min_count
        self.block_hours = block_hours

    def fit(self, X, y):
        if self.min_count < 1 or self.block_hours < 1:
            raise ValueError("min_count and block_hours must be positive")
        frame = X.copy()
        frame["time_block"] = frame["departure_hour"] // self.block_hours
        frame["target"] = np.asarray(y)
        self.global_median_ = float(np.median(y))
        self.groups_ = []
        for columns in (("pickup_zone", "dropoff_zone", "time_block"),
                        ("pickup_zone", "dropoff_zone"), ("pickup_zone",)):
            stats = frame.groupby(list(columns))["target"].agg(["median", "count"])
            mapping = {}
            for key, row in stats.iterrows():
                if row["count"] >= self.min_count:
                    mapping[key if isinstance(key, tuple) else (key,)] = float(row["median"])
            self.groups_.append((columns, mapping))
        return self

    def predict_with_levels(self, X):
        check_is_fitted(self, "groups_")
        frame = X.copy()
        frame["time_block"] = frame["departure_hour"] // self.block_hours
        predictions = np.full(len(frame), self.global_median_)
        levels = np.full(len(frame), "global", dtype=object)
        unresolved = np.ones(len(frame), dtype=bool)
        for (columns, mapping), label in zip(self.groups_, ("route_time", "route", "pickup"), strict=True):
            for index, key in enumerate(frame.loc[:, list(columns)].itertuples(index=False, name=None)):
                if unresolved[index] and key in mapping:
                    predictions[index], levels[index], unresolved[index] = mapping[key], label, False
        return predictions, levels

    def predict(self, X):
        return self.predict_with_levels(X)[0]


def candidates(seed=42):
    models = {
        "global_median": Pipeline([("features", TripFeatures()), ("model", DummyRegressor(strategy="median"))]),
        "route_time_median": Pipeline([("features", TripFeatures()), ("model", RouteMedian())]),
    }
    for leaves in (15, 31):
        encoder = ColumnTransformer([
            ("zones", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                                     max_categories=254), ["pickup_zone", "dropoff_zone"]),
            ("time", "passthrough", ["departure_hour", "departure_weekday"]),
        ], remainder="drop")
        models[f"hist_gradient_boosting_{leaves}"] = Pipeline([
            ("features", TripFeatures()), ("encode", encoder),
            ("model", HistGradientBoostingRegressor(
                loss="absolute_error", max_iter=150, learning_rate=0.1,
                max_leaf_nodes=leaves, min_samples_leaf=30, l2_regularization=1.0,
                max_bins=255, categorical_features=[True, True, False, True],
                early_stopping=False, random_state=seed,
            )),
        ])
    return models
