from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def build_customer_metrics(
    customers: DataFrame,
    order_metrics: DataFrame,
) -> DataFrame:
    """Build customer-level metrics from delivered orders."""

    delivered_orders = order_metrics.filter(F.col("order_status") == "delivered")

    customer_orders = customers.select(
        "customer_id",
        "customer_unique_id",
    ).join(
        delivered_orders,
        on="customer_id",
        how="inner",
    )

    aggregated_metrics = customer_orders.groupBy("customer_unique_id").agg(
        F.countDistinct("order_id").alias("total_orders"),
        F.sum("total_items").alias("total_items"),
        F.sum("payment_value").alias("total_spent"),
        F.avg("payment_value").alias("average_order_value"),
        F.min("order_purchase_timestamp").alias("first_order_date"),
        F.max("order_purchase_timestamp").alias("last_order_date"),
    )

    result = (
        customers.select("customer_unique_id")
        .distinct()
        .join(
            aggregated_metrics,
            on="customer_unique_id",
            how="left",
        )
    )

    return result.select(
        "customer_unique_id",
        F.coalesce(F.col("total_orders"), F.lit(0)).alias("total_orders"),
        F.coalesce(F.col("total_items"), F.lit(0)).alias("total_items"),
        F.coalesce(F.col("total_spent"), F.lit(0.0)).alias("total_spent"),
        F.coalesce(
            F.col("average_order_value"),
            F.lit(0.0),
        ).alias("average_order_value"),
        "first_order_date",
        "last_order_date",
        F.datediff(
            F.to_date("last_order_date"),
            F.to_date("first_order_date"),
        ).alias("customer_lifetime_days"),
    )
