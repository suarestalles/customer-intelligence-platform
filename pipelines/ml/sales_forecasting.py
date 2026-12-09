from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

FEATURE_COLUMNS = (
    "orders_lag_1",
    "orders_lag_2",
    "orders_lag_4",
    "rolling_mean_4",
    "week_sin",
    "week_cos",
    "time_index",
)


def build_forecasting_features(
    weekly_data: pd.DataFrame,
) -> pd.DataFrame:
    """Build leakage-safe features for one-week-ahead forecasting."""
    required_columns = {"week_start", "total_orders"}

    if not required_columns.issubset(weekly_data.columns):
        raise ValueError(f"weekly_data must contain columns: {sorted(required_columns)}")

    data = weekly_data[["week_start", "total_orders"]].copy()

    data["week_start"] = pd.to_datetime(data["week_start"])
    data["total_orders"] = pd.to_numeric(
        data["total_orders"],
        errors="raise",
    )

    if data[["week_start", "total_orders"]].isna().any().any():
        raise ValueError("Weekly data cannot contain null values.")

    if data["week_start"].duplicated().any():
        raise ValueError("Each week must appear only once.")

    data = data.sort_values("week_start").reset_index(drop=True)

    if (data["total_orders"] < 0).any():
        raise ValueError("Order counts cannot be negative.")

    if not np.all(data["total_orders"] % 1 == 0):
        raise ValueError("Order counts must be integers.")

    gaps = data["week_start"].diff().dropna()

    expected_gap = np.timedelta64(7, "D")

    if not (gaps.to_numpy(dtype="timedelta64[ns]") == expected_gap).all():
        raise ValueError("Weekly dates must be consecutive.")

    features = data.rename(columns={"total_orders": "actual"}).copy()

    features["orders_lag_1"] = features["actual"].shift(1)
    features["orders_lag_2"] = features["actual"].shift(2)
    features["orders_lag_4"] = features["actual"].shift(4)

    features["rolling_mean_4"] = features["actual"].shift(1).rolling(window=4).mean()

    week_of_year = features["week_start"].dt.isocalendar().week.astype(int)

    features["week_sin"] = np.sin(2 * np.pi * week_of_year / 52.0)

    features["week_cos"] = np.cos(2 * np.pi * week_of_year / 52.0)

    features["time_index"] = np.arange(len(features))

    return features


def walk_forward_forecast(
    features: pd.DataFrame,
    initial_train_weeks: int = 50,
) -> pd.DataFrame:
    """Evaluate one-week-ahead predictions with an expanding training window."""
    if initial_train_weeks < 5:
        raise ValueError("At least five initial weeks are required.")

    if len(features) <= initial_train_weeks:
        raise ValueError("The dataset must contain weeks after the initial training period.")

    predictions = []

    for position in range(max(initial_train_weeks, 52), len(features)):
        train = features.iloc[:position].dropna(subset=list(FEATURE_COLUMNS))

        test = features.iloc[[position]]

        model = LinearRegression()

        model.fit(
            train[list(FEATURE_COLUMNS)],
            train["actual"],
        )

        linear_prediction = model.predict(test[list(FEATURE_COLUMNS)])[0]

        predictions.append(
            {
                "week_start": test["week_start"].iloc[0],
                "actual": test["actual"].iloc[0],
                "naive_prediction": test["orders_lag_1"].iloc[0],
                "seasonal_naive_prediction": (features["actual"].iloc[position - 52]),
                "linear_prediction": max(0.0, linear_prediction),
            }
        )

    return pd.DataFrame(predictions)


def evaluate_forecasts(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate comparable forecasting metrics."""
    results = []

    for model_name, prediction_column in (
        ("Naive", "naive_prediction"),
        ("Seasonal Naive", "seasonal_naive_prediction"),
        ("Linear Regression", "linear_prediction"),
    ):
        errors = predictions["actual"] - predictions[prediction_column]

        results.append(
            {
                "model": model_name,
                "mae": errors.abs().mean(),
                "rmse": np.sqrt(np.mean(errors**2)),
                "wape_percent": (errors.abs().sum() / predictions["actual"].sum() * 100),
                "bias": (predictions[prediction_column] - predictions["actual"]).mean(),
            }
        )

    return pd.DataFrame(results).sort_values("mae").reset_index(drop=True)
