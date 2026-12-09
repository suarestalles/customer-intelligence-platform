from pathlib import Path
from statistics import median
from time import perf_counter

import duckdb
import numpy as np
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "external" / "olist" / "raw"

ORDERS_PATH = RAW_DATA_DIR / "olist_orders_dataset.csv"
ORDER_ITEMS_PATH = RAW_DATA_DIR / "olist_order_items_dataset.csv"
PAYMENTS_PATH = RAW_DATA_DIR / "olist_order_payments_dataset.csv"

REPETITIONS = 3


def sql_path(path: Path) -> str:
    """Return a safely quoted path for a DuckDB SQL string literal."""
    return str(path.resolve()).replace("\\", "/").replace("'", "''")


def benchmark_spark(spark: SparkSession) -> tuple[float, dict[str, float]]:
    orders = load_orders(spark)
    order_items = load_order_items(spark)
    payments = load_payments(spark)

    def execute() -> dict[str, float]:
        result = build_order_metrics(orders, order_items, payments)

        row = result.agg(
            F.count("*").alias("order_count"),
            F.countDistinct("order_id").alias("unique_order_count"),
            F.sum("total_items").alias("total_items"),
            F.sum("product_value").alias("product_value"),
            F.sum("freight_value").alias("freight_value"),
            F.sum("payment_value").alias("payment_value"),
        ).first()

        if row is None:
            raise RuntimeError("Spark returned no benchmark result.")

        return {key: float(value) for key, value in row.asDict().items()}

    # Warm-up: excluded from measurements.
    expected = execute()

    timings = []

    for _ in range(REPETITIONS):
        start = perf_counter()
        actual = execute()
        timings.append(perf_counter() - start)

        if actual != expected:
            raise AssertionError("Spark benchmark results changed between runs.")

    return median(timings), expected


def benchmark_duckdb() -> tuple[float, dict[str, float]]:
    orders_path = sql_path(ORDERS_PATH)
    items_path = sql_path(ORDER_ITEMS_PATH)
    payments_path = sql_path(PAYMENTS_PATH)

    query = f"""
        WITH orders AS (
            SELECT order_id
            FROM read_csv_auto('{orders_path}', header = true)
        ),
        items_metrics AS (
            SELECT
                order_id,
                COUNT(*) AS total_items,
                SUM(price) AS product_value,
                SUM(freight_value) AS freight_value
            FROM read_csv_auto('{items_path}', header = true)
            GROUP BY order_id
        ),
        payment_metrics AS (
            SELECT
                order_id,
                SUM(payment_value) AS payment_value
            FROM read_csv_auto('{payments_path}', header = true)
            GROUP BY order_id
        ),
        order_metrics AS (
            SELECT
                orders.order_id,
                COALESCE(items_metrics.total_items, 0) AS total_items,
                COALESCE(items_metrics.product_value, 0) AS product_value,
                COALESCE(items_metrics.freight_value, 0) AS freight_value,
                COALESCE(payment_metrics.payment_value, 0) AS payment_value
            FROM orders
            LEFT JOIN items_metrics USING (order_id)
            LEFT JOIN payment_metrics USING (order_id)
        )
        SELECT
            COUNT(*) AS order_count,
            COUNT(DISTINCT order_id) AS unique_order_count,
            SUM(total_items) AS total_items,
            SUM(product_value) AS product_value,
            SUM(freight_value) AS freight_value,
            SUM(payment_value) AS payment_value
        FROM order_metrics
    """

    with duckdb.connect() as connection:

        def execute() -> dict[str, float]:
            row = connection.execute(query).fetchone()

            if row is None:
                raise RuntimeError("DuckDB returned no benchmark result.")

            columns = [
                "order_count",
                "unique_order_count",
                "total_items",
                "product_value",
                "freight_value",
                "payment_value",
            ]

            return {key: float(value) for key, value in zip(columns, row, strict=True)}

        # Warm-up: excluded from measurements.
        expected = execute()

        timings = []

        for _ in range(REPETITIONS):
            start = perf_counter()
            actual = execute()
            timings.append(perf_counter() - start)

            if actual != expected:
                raise AssertionError("DuckDB benchmark results changed between runs.")

    return median(timings), expected


def main() -> None:
    for path in [ORDERS_PATH, ORDER_ITEMS_PATH, PAYMENTS_PATH]:
        if not path.exists():
            raise FileNotFoundError(f"Dataset not found: {path}")

    spark = create_spark_session(
        app_name="SparkVsDuckDBBenchmark",
        master="local[*]",
    )

    try:
        print("Running Spark benchmark...")
        spark_time, spark_result = benchmark_spark(spark)

        print("\nRunning DuckDB benchmark...")
        duckdb_time, duckdb_result = benchmark_duckdb()

        print("\n--- Result validation ---")

        for key in spark_result:
            spark_value = spark_result[key]
            duckdb_value = duckdb_result[key]

            matches = np.isclose(
                spark_value,
                duckdb_value,
                rtol=1e-9,
                atol=1e-6,
            )

            print(f"{key}: Spark={spark_value:,.6f} | DuckDB={duckdb_value:,.6f} | Match={matches}")

            if not matches:
                raise AssertionError(f"Benchmark results differ for '{key}'.")

        print("\n--- Benchmark results ---")
        print(f"Repetitions: {REPETITIONS}")
        print("Metric: median execution time (warm-up excluded)")
        print(f"Spark:  {spark_time:.4f} seconds")
        print(f"DuckDB: {duckdb_time:.4f} seconds")

        if spark_time < duckdb_time:
            ratio = duckdb_time / spark_time
            print(f"Spark was {ratio:.2f}x faster in this benchmark.")
        else:
            ratio = spark_time / duckdb_time
            print(f"DuckDB was {ratio:.2f}x faster in this benchmark.")

        print(
            "\nNote: Spark session startup is excluded. "
            "Both engines read the same CSV inputs and execute "
            "the equivalent order_metrics aggregation."
        )

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
