"""One feature implementation shared by offline training and future serving."""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from triptime.data import FEATURE_COLUMNS, dst_dates

INPUT_COLUMNS = ("pickup_zone", "dropoff_zone", "pickup_at")


class TripFeatures(TransformerMixin, BaseEstimator):
    """Validate the request contract; never select labels or post-trip fields."""

    def fit(self, X, y=None):
        self.transform(X)
        return self

    def transform(self, X):
        frame = pd.DataFrame(X)
        missing = set(INPUT_COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"Missing request fields: {sorted(missing)}")
        if frame.empty:
            raise ValueError("At least one trip is required")
        result = pd.DataFrame(index=frame.index)
        for column in INPUT_COLUMNS[:2]:
            if frame[column].map(lambda v: isinstance(v, (bool, np.bool_))).any():
                raise ValueError(f"{column} must be integer zone IDs, not booleans")
            values = pd.to_numeric(frame[column], errors="raise")
            if not (values.notna() & values.between(1, 263) & (values % 1 == 0)).all():
                raise ValueError(f"{column} must contain zone IDs 1 through 263")
            result[column] = values.astype(int)
        timestamps = pd.to_datetime(frame["pickup_at"], format="mixed", errors="raise")
        if timestamps.isna().any() or timestamps.dt.tz is not None:
            raise ValueError("pickup_at must be a non-null timezone-naive NYC local timestamp")
        if (timestamps.dt.year < 2007).any():
            raise ValueError("Only 2007+ NYC local timestamps are supported")
        excluded = {day for year in timestamps.dt.year.unique() for day in dst_dates(int(year))}
        if timestamps.dt.date.isin(excluded).any():
            raise ValueError("DST transition dates are outside the initial model scope")
        result["departure_hour"] = timestamps.dt.hour
        result["departure_weekday"] = timestamps.dt.isocalendar().day.astype(int)
        return result.loc[:, list(FEATURE_COLUMNS)]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(FEATURE_COLUMNS, dtype=object)
