import joblib
import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from triptime.evaluation import choose_winner, evaluate_predictions
from triptime.features import TripFeatures
from triptime.models import candidates, RouteMedian


def test_features_ignore_leakage_and_match_calendar():
    frame = pd.DataFrame([{"pickup_zone": 1, "dropoff_zone": 2, "pickup_at": "2024-02-05T13:30:00",
                           "duration_minutes": 9999, "trip_distance": 9999, "departure_hour": 23}])
    result = TripFeatures().fit_transform(frame)
    assert result.iloc[0].tolist() == [1, 2, 13, 1]
    frame["duration_minutes"] = -100
    pd.testing.assert_frame_equal(result, TripFeatures().transform(frame))


@pytest.mark.parametrize("change", [
    {"pickup_zone": 264}, {"dropoff_zone": None}, {"pickup_zone": 1.5}, {"pickup_zone": True},
    {"pickup_at": "2024-03-10T01:30:00"}, {"pickup_at": "2024-11-03T01:30:00"},
    {"pickup_at": "2024-02-01T10:00:00Z"}, {"pickup_at": None},
])
def test_request_contract_rejects_invalid_values(change):
    request = {"pickup_zone": 1, "dropoff_zone": 2, "pickup_at": "2024-02-01T12:00:00"}
    request.update(change)
    with pytest.raises(ValueError):
        TripFeatures().transform([request])


def test_hierarchical_fallback():
    frame = pd.DataFrame({"pickup_zone": [1, 1, 1, 1, 3, 3], "dropoff_zone": [2, 2, 2, 2, 4, 4],
                          "departure_hour": [0, 0, 6, 6, 0, 0], "departure_weekday": [1] * 6})
    model = RouteMedian(min_count=2).fit(frame, [10, 10, 20, 20, 40, 40])
    requests = pd.DataFrame({"pickup_zone": [1, 1, 1, 9], "dropoff_zone": [2, 2, 8, 8],
                             "departure_hour": [0, 12, 0, 0], "departure_weekday": [1] * 4})
    predictions, levels = model.predict_with_levels(requests)
    assert predictions.tolist() == [10, 15, 15, 20]
    assert levels.tolist() == ["route_time", "route", "pickup", "global"]


def test_boosting_handles_all_zone_ids_and_unseen_categories(tmp_path):
    frame = pd.DataFrame({"pickup_zone": list(range(1, 264)), "dropoff_zone": [1] * 263,
                          "pickup_at": ["2024-01-02T12:00:00"] * 263})
    model = candidates()["hist_gradient_boosting_15"]
    model.set_params(model__max_iter=3)
    request = [{"pickup_zone": 263, "dropoff_zone": 263, "pickup_at": "2024-02-02T13:00:00"}]
    with threadpool_limits(limits=2):
        model.fit(frame, np.arange(263) % 60 + 1)
        prediction = model.predict(request)
        path = tmp_path / "model.joblib"
        joblib.dump(model, path)
        np.testing.assert_array_equal(joblib.load(path).predict(request), prediction)
    assert np.isfinite(prediction).all()


def test_metrics_and_selection_use_training_route_frequency():
    train = pd.DataFrame({"pickup_zone": [1], "dropoff_zone": [2]})
    sample = pd.DataFrame({"pickup_zone": [1, 3], "dropoff_zone": [2, 4],
                           "pickup_at": ["2024-02-01", "2024-02-02"], "duration_minutes": [10, 30]})
    report = evaluate_predictions(train, sample, [15, 15])
    assert report["overall"]["mae_minutes"] == 10
    assert {row["route_frequency"] for row in report["by_training_route_frequency"]} == {"rare_1_to_19", "unseen"}
    assert choose_winner({"b": report, "a": report}) == "a"
