from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def build_customer_rfm(customer_metrics: DataFrame) -> DataFrame:
    """Calculate RFM metrics, quintile scores, and customer segments."""

    eligible_customers = customer_metrics.filter(F.col("total_orders") > 0)

    reference_date = customer_metrics.agg(
        F.max(F.to_date("last_order_date")).alias("max_order_date")
    )

    rfm = eligible_customers.crossJoin(reference_date).select(
        "customer_unique_id",
        F.datediff(
            F.col("max_order_date"),
            F.to_date("last_order_date"),
        ).alias("recency"),
        F.col("total_orders").alias("frequency"),
        F.col("total_spent").alias("monetary"),
    )

    recency_window = Window.orderBy(
        F.col("recency").desc(),
        F.col("customer_unique_id").asc(),
    )

    frequency_window = Window.orderBy(
        F.col("frequency").asc(),
        F.col("customer_unique_id").asc(),
    )

    monetary_window = Window.orderBy(
        F.col("monetary").asc(),
        F.col("customer_unique_id").asc(),
    )

    scores = (
        rfm.withColumn("recency_score", F.ntile(5).over(recency_window))
        .withColumn("frequency_score", F.ntile(5).over(frequency_window))
        .withColumn("monetary_score", F.ntile(5).over(monetary_window))
        .withColumn(
            "rfm_score",
            F.col("recency_score") + F.col("frequency_score") + F.col("monetary_score"),
        )
    )

    return scores.withColumn(
        "segment",
        F.when(F.col("rfm_score") >= 13, "Champions")
        .when(F.col("rfm_score") >= 10, "Loyal Customers")
        .when(F.col("rfm_score") >= 7, "Potential Loyalists")
        .when(F.col("rfm_score") >= 4, "At Risk")
        .otherwise("Lost"),
    )
