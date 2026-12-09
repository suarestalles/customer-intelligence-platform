from pathlib import Path

import duckdb
import numpy as np

from pipelines.spark.customer_data import load_customers
from pipelines.spark.customer_metrics import build_customer_metrics
from pipelines.spark.customer_rfm import build_customer_rfm
from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"

KEY_COLUMN = "customer_unique_id"

EXACT_COLUMNS = [
    "recency",
    "frequency",
    "recency_score",
    "frequency_score",
    "monetary_score",
    "rfm_score",
    "segment",
]


def main() -> None:
    spark = create_spark_session(
        app_name="ReconcileSparkCustomerRFM",
        master="local[*]",
    )

    try:
        print("Building customer_rfm with PySpark...")

        customers = load_customers(spark)
        orders = load_orders(spark)
        order_items = load_order_items(spark)
        payments = load_payments(spark)

        order_metrics = build_order_metrics(
            orders,
            order_items,
            payments,
        )

        customer_metrics = build_customer_metrics(
            customers,
            order_metrics,
        )

        spark_result = build_customer_rfm(customer_metrics).toPandas()

        print("Reading customer_rfm from DuckDB/dbt...")

        with duckdb.connect(
            str(DATABASE_PATH),
            read_only=True,
        ) as connection:
            duckdb_result = connection.execute("SELECT * FROM dbt_dev.customer_rfm").fetchdf()

        print("\n--- Row counts ---")
        print(f"Spark rows: {len(spark_result):,}")
        print(f"DuckDB rows: {len(duckdb_result):,}")

        if len(spark_result) != len(duckdb_result):
            raise AssertionError("Row counts do not match.")

        spark_duplicates = spark_result[KEY_COLUMN].duplicated().sum()
        duckdb_duplicates = duckdb_result[KEY_COLUMN].duplicated().sum()

        print("\n--- Duplicate customer IDs ---")
        print(f"Spark: {spark_duplicates}")
        print(f"DuckDB: {duckdb_duplicates}")

        if spark_duplicates or duckdb_duplicates:
            raise AssertionError("Duplicate customer IDs found.")

        merged = spark_result.merge(
            duckdb_result,
            on=KEY_COLUMN,
            how="outer",
            suffixes=("_spark", "_duckdb"),
            indicator=True,
            validate="one_to_one",
        )

        left_only = (merged["_merge"] == "left_only").sum()
        right_only = (merged["_merge"] == "right_only").sum()

        print("\n--- Key comparison ---")
        print(f"Spark only: {left_only}")
        print(f"DuckDB only: {right_only}")

        if left_only or right_only:
            raise AssertionError("Customer IDs do not match.")

        print("\n--- Exact column comparison ---")

        for column in EXACT_COLUMNS:
            spark_values = merged[f"{column}_spark"]
            duckdb_values = merged[f"{column}_duckdb"]

            differences = (spark_values != duckdb_values).sum()

            print(f"{column}: {differences} differences")

            if differences:
                raise AssertionError(f"Column '{column}' contains differences.")

        print("\n--- Monetary comparison ---")

        monetary_matches = np.isclose(
            merged["monetary_spark"],
            merged["monetary_duckdb"],
            rtol=1e-9,
            atol=1e-6,
            equal_nan=True,
        )

        monetary_differences = int((~monetary_matches).sum())

        max_monetary_difference = np.abs(merged["monetary_spark"] - merged["monetary_duckdb"]).max()

        print(f"Differences: {monetary_differences}")
        print(f"Maximum absolute difference: {max_monetary_difference}")

        if monetary_differences:
            raise AssertionError("Monetary values do not match.")

        print("\nReconciliation successful: all columns match.")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
