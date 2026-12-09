from pathlib import Path

import duckdb

from pipelines.ml.sales_forecasting import (
    build_forecasting_features,
    evaluate_forecasts,
    walk_forward_forecast,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"

QUERY = """
SELECT
    DATE_TRUNC(
        'week',
        order_purchase_timestamp
    ) AS week_start,

    COUNT(DISTINCT order_id) AS total_orders

FROM raw.orders

WHERE
    order_purchase_timestamp >= TIMESTAMP '2017-01-02 00:00:00'
    AND order_purchase_timestamp < TIMESTAMP '2018-08-27 00:00:00'

GROUP BY 1
ORDER BY 1
"""


def main() -> None:
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found: {DATABASE_PATH}")

    connection = duckdb.connect(
        str(DATABASE_PATH),
        read_only=True,
    )

    try:
        weekly_data = connection.execute(QUERY).df()
        weekly_data = weekly_data.sort_values("week_start").reset_index(drop=True)

        weekly_data["weekly_change"] = weekly_data["total_orders"].diff()

        weekly_data["weekly_growth_pct"] = (
            weekly_data["total_orders"].pct_change(fill_method=None).mul(100)
        )

        print("\nWeekly demand changes:")

        print(
            weekly_data[
                [
                    "week_start",
                    "total_orders",
                    "weekly_change",
                    "weekly_growth_pct",
                ]
            ]
            .tail(20)
            .round(2)
            .to_string(index=False)
        )

        print("\nWeekly growth statistics:")

        print(weekly_data["weekly_growth_pct"].describe().round(2))
    finally:
        connection.close()

    features = build_forecasting_features(weekly_data)

    predictions = walk_forward_forecast(
        features,
        initial_train_weeks=50,
    )

    predictions["linear_error"] = predictions["linear_prediction"] - predictions["actual"]

    predictions["linear_absolute_error"] = predictions["linear_error"].abs()

    predictions["naive_error"] = predictions["naive_prediction"] - predictions["actual"]

    print("\nLargest Linear Regression errors:")

    largest_errors = predictions.nlargest(
        10,
        "linear_absolute_error",
    )

    print(
        largest_errors[
            [
                "week_start",
                "actual",
                "linear_prediction",
                "linear_error",
                "naive_prediction",
                "naive_error",
            ]
        ]
        .round(2)
        .to_string(index=False)
    )

    print("\nError distribution:")

    print(predictions[["linear_error", "naive_error"]].describe().round(2))

    metrics = evaluate_forecasts(predictions)

    print(f"Total observations: {len(weekly_data)}")
    print("Training history: 50 weeks")
    print(f"Evaluation weeks: {len(predictions)}")

    print("\nModel comparison:")
    print(metrics.round(2).to_string(index=False))

    print("\nWeekly predictions:")
    print(predictions.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
