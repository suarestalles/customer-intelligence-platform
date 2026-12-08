from datetime import datetime

from pyspark.sql.types import (
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from pipelines.spark.order_data import load_orders
from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.order_metrics import build_order_metrics
from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session


def test_build_order_metrics_aggregates_without_fanout() -> None:
    spark = create_spark_session(
        app_name="OrderMetricsUnitTest",
        master="local[2]",
    )

    try:
        orders_schema = StructType(
            [
                StructField("order_id", StringType(), nullable=False),
                StructField("customer_id", StringType(), nullable=False),
                StructField("order_status", StringType(), nullable=True),
                StructField("order_purchase_timestamp", TimestampType(), nullable=True),
                StructField("order_approved_at", TimestampType(), nullable=True),
                StructField("order_delivered_carrier_date", TimestampType(), nullable=True),
                StructField("order_delivered_customer_date", TimestampType(), nullable=True),
                StructField("order_estimated_delivery_date", TimestampType(), nullable=True),
            ]
        )

        orders = spark.createDataFrame(
            [
                (
                    "order-1",
                    "customer-1",
                    "delivered",
                    datetime(2017, 1, 1),
                    None,
                    None,
                    None,
                    None,
                ),
                (
                    "order-2",
                    "customer-2",
                    "canceled",
                    datetime(2017, 1, 2),
                    None,
                    None,
                    None,
                    None,
                ),
            ],
            schema=orders_schema,
        )

        order_items = spark.createDataFrame(
            [
                ("order-1", 1, 100.0, 10.0),
                ("order-1", 2, 50.0, 5.0),
                ("order-1", 3, 25.0, 2.5),
            ],
            ["order_id", "order_item_id", "price", "freight_value"],
        )

        payments = spark.createDataFrame(
            [
                ("order-1", 1, 100.0),
                ("order-1", 2, 77.5),
            ],
            ["order_id", "payment_sequential", "payment_value"],
        )

        result = build_order_metrics(orders, order_items, payments)
        rows = {row["order_id"]: row for row in result.collect()}

        assert len(rows) == 2

        first_order = rows["order-1"]
        assert first_order["total_items"] == 3
        assert first_order["product_value"] == 175.0
        assert first_order["freight_value"] == 17.5
        assert first_order["payment_value"] == 177.5

        second_order = rows["order-2"]
        assert second_order["total_items"] == 0
        assert second_order["product_value"] == 0.0
        assert second_order["freight_value"] == 0.0
        assert second_order["payment_value"] == 0.0

    finally:
        spark.stop()


def test_build_order_metrics_with_olist_data() -> None:
    spark = create_spark_session(
        app_name="OrderMetricsIntegrationTest",
        master="local[2]",
    )

    try:
        orders = load_orders(spark)
        order_items = load_order_items(spark)
        payments = load_payments(spark)

        result = build_order_metrics(
            orders=orders,
            order_items=order_items,
            payments=payments,
        )

        assert result.count() == 99_441
        assert result.select("order_id").distinct().count() == 99_441

        assert result.columns == [
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
            "total_items",
            "product_value",
            "freight_value",
            "payment_value",
        ]

    finally:
        spark.stop()
