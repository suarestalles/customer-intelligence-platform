from datetime import datetime

from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from pipelines.spark.customer_data import load_customers
from pipelines.spark.customer_metrics import build_customer_metrics
from pipelines.spark.customer_rfm import build_customer_rfm
from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session


def test_build_customer_rfm_generates_scores_and_segments() -> None:
    spark = create_spark_session(
        app_name="CustomerRFMUnitTest",
        master="local[2]",
    )

    try:
        schema = StructType(
            [
                StructField("customer_unique_id", StringType(), False),
                StructField("total_orders", IntegerType(), False),
                StructField("total_spent", DoubleType(), False),
                StructField("last_order_date", TimestampType(), True),
            ]
        )

        customers: list[tuple[str, int, float, datetime | None]] = [
            (
                f"customer-{number:02d}",
                1,
                100.0,
                datetime(2026, 12, 1),
            )
            for number in range(1, 11)
        ]

        # This customer has no delivered orders and must not enter RFM.
        customers.append(("customer-inactive", 0, 0.0, None))

        customer_metrics = spark.createDataFrame(
            customers,
            schema=schema,
        )

        result = build_customer_rfm(customer_metrics)

        rows = {row["customer_unique_id"]: row for row in result.collect()}

        assert len(rows) == 10
        assert "customer-inactive" not in rows

        for number in range(1, 11):
            customer_id = f"customer-{number:02d}"
            row = rows[customer_id]

            expected_score = ((number - 1) // 2) + 1

            assert row["recency"] == 0
            assert row["frequency"] == 1
            assert row["monetary"] == 100.0

            # All values tie, so customer_unique_id ASC
            # determines the NTILE assignment.
            assert row["recency_score"] == expected_score
            assert row["frequency_score"] == 1
            assert row["monetary_score"] == expected_score

            assert row["rfm_score"] == (expected_score * 2) + 1

        expected_segments = {
            "customer-01": "Low Value Inactive",
            "customer-02": "Low Value Inactive",
            "customer-03": "Low Value Inactive",
            "customer-04": "Low Value Inactive",
            "customer-05": "Other / Developing",
            "customer-06": "Other / Developing",
            "customer-07": "High Value One-Time",
            "customer-08": "High Value One-Time",
            "customer-09": "High Value One-Time",
            "customer-10": "High Value One-Time",
        }

        for customer_id, expected_segment in expected_segments.items():
            assert rows[customer_id]["segment"] == expected_segment

    finally:
        spark.stop()


def test_build_customer_rfm_with_olist_data() -> None:
    spark = create_spark_session(
        app_name="OlistCustomerRFMTest",
        master="local[2]",
    )

    try:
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

        result = build_customer_rfm(customer_metrics)

        assert result.count() == 93358
        assert result.select("customer_unique_id").distinct().count() == 93358

        assert (
            result.filter(
                (result.recency_score < 1)
                | (result.recency_score > 5)
                | (result.frequency_score < 1)
                | (result.frequency_score > 5)
                | (result.monetary_score < 1)
                | (result.monetary_score > 5)
            ).count()
            == 0
        )

        assert (
            result.filter(
                result.rfm_score
                != (result.recency_score + result.frequency_score + result.monetary_score)
            ).count()
            == 0
        )

        assert result.filter(result.segment.isNull()).count() == 0

        assert result.filter((result.rfm_score < 3) | (result.rfm_score > 15)).count() == 0

    finally:
        spark.stop()
