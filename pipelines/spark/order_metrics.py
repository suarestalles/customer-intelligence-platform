from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def build_order_metrics(
    orders: DataFrame,
    order_items: DataFrame,
    payments: DataFrame,
) -> DataFrame:
    """Build one analytical row per order."""
    items_metrics = order_items.groupBy("order_id").agg(
        F.count("*").alias("total_items"),
        F.sum("price").alias("product_value"),
        F.sum("freight_value").alias("freight_value"),
    )

    payment_metrics = payments.groupBy("order_id").agg(
        F.sum("payment_value").alias("payment_value"),
    )

    return (
        orders.join(items_metrics, on="order_id", how="left")
        .join(payment_metrics, on="order_id", how="left")
        .select(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
            F.coalesce(F.col("total_items"), F.lit(0)).alias("total_items"),
            F.coalesce(F.col("product_value"), F.lit(0.0)).alias("product_value"),
            F.coalesce(F.col("freight_value"), F.lit(0.0)).alias("freight_value"),
            F.coalesce(F.col("payment_value"), F.lit(0.0)).alias("payment_value"),
        )
    )
