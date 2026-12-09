from statistics import median
from time import perf_counter

import duckdb
from pyspark import StorageLevel
from pyspark.sql import functions as F

from pipelines.spark.customer_data import load_customers
from pipelines.spark.customer_metrics import build_customer_metrics
from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session

REPETITIONS = 3


DUCKDB_RFM_QUERY = """
WITH reference_date AS (
    SELECT MAX(CAST(last_order_date AS DATE)) AS max_order_date
    FROM customer_metrics
),
rfm AS (
    SELECT
        cm.customer_unique_id,
        DATE_DIFF(
            'day',
            CAST(reference_date.max_order_date AS DATE),
            CAST(cm.last_order_date AS DATE)
        ) * -1 AS recency,
        cm.total_orders AS frequency,
        cm.total_spent AS monetary
    FROM customer_metrics AS cm
    CROSS JOIN reference_date
    WHERE cm.total_orders > 0
),
scores AS (
    SELECT
        customer_unique_id,
        recency,
        frequency,
        monetary,
        NTILE(5) OVER (
            ORDER BY recency DESC, customer_unique_id ASC
        ) AS recency_score,
        NTILE(5) OVER (
            ORDER BY frequency ASC, customer_unique_id ASC
        ) AS frequency_score,
        NTILE(5) OVER (
            ORDER BY monetary ASC, customer_unique_id ASC
        ) AS monetary_score
    FROM rfm
),
classified AS (
    SELECT
        *,
        recency_score + frequency_score + monetary_score AS rfm_score
    FROM scores
)
SELECT
    COUNT(*) AS customer_count,
    SUM(rfm_score) AS total_rfm_score
FROM classified
"""


def main() -> None:
    spark = create_spark_session(
        app_name="SparkRFMVsDuckDBBenchmark",
        master="local[*]",
    )

    customer_metrics = None

    try:
        print("Preparing customer_metrics with Spark...")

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
        ).persist(StorageLevel.MEMORY_AND_DISK)

        customer_metrics.count()

        # Transfer the already prepared input to DuckDB.
        # This setup step is intentionally excluded from the benchmark.
        customer_metrics_pd = customer_metrics.toPandas()

        with duckdb.connect() as connection:
            connection.register("customer_metrics_df", customer_metrics_pd)
            connection.execute(
                """
                CREATE TABLE customer_metrics AS
                SELECT * FROM customer_metrics_df
                """
            )

            def execute_duckdb() -> tuple[int, int]:
                row = connection.execute(DUCKDB_RFM_QUERY).fetchone()

                if row is None:
                    raise RuntimeError("DuckDB returned no RFM result.")

                return int(row[0]), int(row[1])

            def execute_spark() -> tuple[int, int]:
                from pipelines.spark.customer_rfm import (
                    build_customer_rfm,
                )

                result = build_customer_rfm(customer_metrics)

                row = result.agg(
                    F.count("*").alias("customer_count"),
                    F.sum("rfm_score").alias("total_rfm_score"),
                ).first()

                if row is None:
                    raise RuntimeError("Spark returned no RFM result.")

                return int(row["customer_count"]), int(row["total_rfm_score"])

            print("\nWarming up both engines...")
            spark_expected = execute_spark()
            duckdb_expected = execute_duckdb()

            if spark_expected != duckdb_expected:
                raise AssertionError("Spark and DuckDB RFM aggregate results differ.")

            spark_times = []
            duckdb_times = []

            for iteration in range(REPETITIONS):
                print(f"\nRepetition {iteration + 1}/{REPETITIONS}")

                start = perf_counter()
                spark_result = execute_spark()
                spark_times.append(perf_counter() - start)

                start = perf_counter()
                duckdb_result = execute_duckdb()
                duckdb_times.append(perf_counter() - start)

                if spark_result != spark_expected:
                    raise AssertionError("Spark RFM result changed.")

                if duckdb_result != duckdb_expected:
                    raise AssertionError("DuckDB RFM result changed.")

            print("\n--- Result validation ---")
            print(f"Spark:  {spark_expected}")
            print(f"DuckDB: {duckdb_expected}")

            print("\n--- Benchmark results ---")
            print(f"Repetitions: {REPETITIONS}")
            print(f"Spark median:  {median(spark_times):.4f} seconds")
            print(f"DuckDB median: {median(duckdb_times):.4f} seconds")

            spark_time = median(spark_times)
            duckdb_time = median(duckdb_times)

            if spark_time < duckdb_time:
                print(f"Spark was {duckdb_time / spark_time:.2f}x faster.")
            else:
                print(f"DuckDB was {spark_time / duckdb_time:.2f}x faster.")

            print(
                "\nNote: customer_metrics preparation and transfer "
                "to DuckDB are excluded. This benchmark isolates "
                "the RFM window calculations."
            )

    finally:
        if customer_metrics is not None:
            customer_metrics.unpersist()

        spark.stop()


if __name__ == "__main__":
    main()
