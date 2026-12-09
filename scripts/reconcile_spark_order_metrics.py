from pathlib import Path

import duckdb
import numpy as np
from pyspark.sql import DataFrame

from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"

NUMERIC_COLUMNS = [
    "total_items",
    "product_value",
    "freight_value",
    "payment_value",
]

TIMESTAMP_COLUMNS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


def reconcile_order_metrics(
    spark_result: DataFrame,
) -> None:
    """Compare Spark order metrics against the dbt DuckDB model."""

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found: {DATABASE_PATH}")

    spark_df = spark_result.toPandas()

    with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
        duckdb_df = connection.execute("SELECT * FROM dbt_dev.order_metrics").fetchdf()

    print(f"Spark rows: {len(spark_df):,}")
    print(f"DuckDB rows: {len(duckdb_df):,}")

    for name, df in [("Spark", spark_df), ("DuckDB", duckdb_df)]:
        duplicates = df["order_id"].duplicated().sum()
        print(f"{name} duplicate order_id: {duplicates}")

        if duplicates:
            raise AssertionError(f"{name} contains duplicate order_id values.")

    if len(spark_df) != len(duckdb_df):
        raise AssertionError("Different row counts.")

    merged = spark_df.merge(
        duckdb_df,
        on="order_id",
        how="outer",
        suffixes=("_spark", "_duckdb"),
        indicator=True,
        validate="one_to_one",
    )

    missing = merged["_merge"].value_counts().to_dict()
    print(f"Key comparison: {missing}")

    if not (merged["_merge"] == "both").all():
        raise AssertionError("Some order_id values exist in only one result.")

    differences: dict[str, int] = {}

    # Compare categorical and timestamp columns.
    exact_columns = [
        column for column in spark_df.columns if column not in NUMERIC_COLUMNS + ["order_id"]
    ]

    for column in exact_columns:
        left = merged[f"{column}_spark"]
        right = merged[f"{column}_duckdb"]

        if column in TIMESTAMP_COLUMNS:
            left = __import__("pandas").to_datetime(left)
            right = __import__("pandas").to_datetime(right)

        equal = left.eq(right) | (left.isna() & right.isna())
        differences[column] = int((~equal).sum())

    # Compare numeric metrics with floating-point tolerance.
    for numeric_column in NUMERIC_COLUMNS:
        left_numeric = merged[f"{numeric_column}_spark"]
        right_numeric = merged[f"{numeric_column}_duckdb"]

        matches = np.isclose(
            left_numeric.to_numpy(dtype=float),
            right_numeric.to_numpy(dtype=float),
            rtol=1e-9,
            atol=1e-6,
            equal_nan=True,
        )

        difference_count = int((~matches).sum())

        differences[numeric_column] = difference_count

        print(f"{numeric_column}: {difference_count} differences")

        if numeric_column != "total_items":
            max_diff = float(
                np.nanmax(
                    np.abs(left_numeric.to_numpy(dtype=float) - right_numeric.to_numpy(dtype=float))
                )
            )
            print(f"{numeric_column} maximum absolute difference: {max_diff:.12f}")

    print("\nDifferences by column:")

    for column, count in differences.items():
        print(f"{column}: {count}")

    total_differences = sum(differences.values())

    if total_differences:
        raise AssertionError(f"Reconciliation failed: {total_differences} differences found.")

    print("\nReconciliation successful: all columns match.")


def main() -> None:
    spark = create_spark_session(
        app_name="ReconcileSparkOrderMetrics",
    )

    try:
        orders = load_orders(spark)
        order_items = load_order_items(spark)
        payments = load_payments(spark)

        spark_result = build_order_metrics(
            orders,
            order_items,
            payments,
        )

        reconcile_order_metrics(spark_result)

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
