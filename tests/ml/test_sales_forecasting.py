import pandas as pd
import pytest

from pipelines.ml.sales_forecasting import (
    build_forecasting_features,
    evaluate_forecasts,
    walk_forward_forecast,
)


def make_weekly_data(number_of_weeks: int = 60) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "week_start": pd.date_range(
                start="2017-01-02",
                periods=number_of_weeks,
                freq="7D",
            ),
            "total_orders": list(range(10, 10 + number_of_weeks)),
        }
    )


def test_build_forecasting_features_uses_only_previous_weeks() -> None:
    weekly_data = make_weekly_data(10)

    features = build_forecasting_features(weekly_data)

    assert features.loc[4, "orders_lag_1"] == 13
    assert features.loc[4, "orders_lag_2"] == 12
    assert features.loc[4, "orders_lag_4"] == 10
    assert features.loc[4, "rolling_mean_4"] == 11.5

    assert pd.isna(features.loc[0, "orders_lag_1"])
    assert pd.isna(features.loc[3, "rolling_mean_4"])


def test_build_forecasting_features_rejects_missing_weeks() -> None:
    weekly_data = make_weekly_data(10).drop(index=5)

    with pytest.raises(ValueError, match="consecutive"):
        build_forecasting_features(weekly_data)


def test_walk_forward_forecast_returns_expected_number_of_predictions() -> None:
    weekly_data = make_weekly_data(60)
    features = build_forecasting_features(weekly_data)

    predictions = walk_forward_forecast(
        features,
        initial_train_weeks=50,
    )

    assert len(predictions) == 8
    assert predictions["week_start"].iloc[0] == pd.Timestamp("2018-01-01")
    assert predictions["actual"].iloc[0] == 62
    assert predictions["naive_prediction"].iloc[0] == 61
    assert predictions["seasonal_naive_prediction"].iloc[0] == 10


def test_evaluate_forecasts_returns_all_models() -> None:
    predictions = pd.DataFrame(
        {
            "actual": [100, 120, 110],
            "naive_prediction": [90, 130, 100],
            "seasonal_naive_prediction": [105, 115, 115],
            "linear_prediction": [95, 115, 115],
        }
    )

    metrics = evaluate_forecasts(predictions)

    assert set(metrics["model"]) == {
        "Naive",
        "Seasonal Naive",
        "Linear Regression",
    }

    naive = metrics.loc[metrics["model"] == "Naive"].iloc[0]

    assert naive["mae"] == pytest.approx(10.0)
