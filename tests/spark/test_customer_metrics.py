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
from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session


def test_build_customer_metrics_aggregates_by_unique_customer() -> None:
    spark = create_spark_session(
        app_name="CustomerMetricsUnitTest",
        master="local[2]",
    )

    try:
        customers_schema = StructType(
            [
                StructField("customer_id", StringType(), False),
                StructField("customer_unique_id", StringType(), False),
            ]
        )

        customers = spark.createDataFrame(
            [
                ("customer-id-1", "unique-1"),
                ("customer-id-2", "unique-1"),
                ("customer-id-3", "unique-2"),
                ("customer-id-4", "unique-3"),
            ],
            schema=customers_schema,
        )

        orders_schema = StructType(
            [
                StructField("order_id", StringType(), False),
                StructField("customer_id", StringType(), False),
                StructField("order_status", StringType(), True),
                StructField("total_items", IntegerType(), True),
                StructField("payment_value", DoubleType(), True),
                StructField(
                    "order_purchase_timestamp",
                    TimestampType(),
                    True,
                ),
            ]
        )

        order_metrics = spark.createDataFrame(
            [
                (
                    "order-1",
                    "customer-id-1",
                    "delivered",
                    2,
                    100.0,
                    datetime(2026, 1, 1),
                ),
                (
                    "order-2",
                    "customer-id-2",
                    "delivered",
                    1,
                    50.0,
                    datetime(2026, 2, 1),
                ),
                (
                    "order-3",
                    "customer-id-3",
                    "canceled",
                    5,
                    500.0,
                    datetime(2026, 3, 1),
                ),
            ],
            schema=orders_schema,
        )

        result = build_customer_metrics(customers, order_metrics)

        rows = {row["customer_unique_id"]: row for row in result.collect()}

        assert len(rows) == 3

        customer = rows["unique-1"]

        assert customer["total_orders"] == 2
        assert customer["total_items"] == 3
        assert customer["total_spent"] == 150.0
        assert customer["average_order_value"] == 75.0
        assert customer["customer_lifetime_days"] == 31

        assert rows["unique-2"]["total_orders"] == 0
        assert rows["unique-2"]["total_spent"] == 0.0
        assert rows["unique-2"]["last_order_date"] is None

        assert rows["unique-3"]["total_orders"] == 0
        assert rows["unique-3"]["total_items"] == 0

    finally:
        spark.stop()


def test_build_customer_metrics_with_olist_data() -> None:
    spark = create_spark_session(
        app_name="OlistCustomerMetricsTest",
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

        result = build_customer_metrics(
            customers,
            order_metrics,
        )

        assert result.count() == 96096
        assert result.select("customer_unique_id").distinct().count() == 96096

        assert result.filter(result.customer_unique_id.isNull()).count() == 0

        assert result.filter(result.total_orders < 0).count() == 0

        assert result.filter(result.total_spent < 0).count() == 0

        assert (
            result.filter((result.total_orders == 0) & result.last_order_date.isNotNull()).count()
            == 0
        )

    finally:
        spark.stop()
