from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def build_customer_rfm(customer_metrics: DataFrame) -> DataFrame:
    """Calculate RFM metrics, scores, and business-rule customer segments."""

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

    monetary_window = Window.orderBy(
        F.col("monetary").asc(),
        F.col("customer_unique_id").asc(),
    )

    scores = (
        rfm.withColumn("recency_score", F.ntile(5).over(recency_window))
        .withColumn(
            "frequency_score",
            F.when(F.col("frequency") == 1, 1)
            .when(F.col("frequency") == 2, 2)
            .when(F.col("frequency") == 3, 3)
            .when(F.col("frequency").between(4, 5), 4)
            .otherwise(5),
        )
        .withColumn("monetary_score", F.ntile(5).over(monetary_window))
        .withColumn(
            "rfm_score",
            F.col("recency_score") + F.col("frequency_score") + F.col("monetary_score"),
        )
    )

    return scores.withColumn(
        "segment",
        F.when(
            (F.col("recency_score") >= 4)
            & (F.col("frequency_score") >= 4)
            & (F.col("monetary_score") >= 4),
            "Champions",
        )
        .when(
            (F.col("recency_score") >= 3)
            & (F.col("frequency_score") >= 2)
            & (F.col("monetary_score") >= 4),
            "Loyal High Value",
        )
        .when(
            (F.col("recency_score") >= 3)
            & (F.col("frequency_score") == 1)
            & (F.col("monetary_score") >= 4),
            "High Value One-Time",
        )
        .when(
            (F.col("recency_score") >= 4)
            & (F.col("frequency_score") == 1)
            & (F.col("monetary_score") <= 3),
            "Recent One-Time Buyers",
        )
        .when(
            (F.col("recency_score") <= 2) & (F.col("monetary_score") >= 4),
            "At Risk High Value",
        )
        .when(
            (F.col("recency_score") <= 2) & (F.col("monetary_score") <= 3),
            "Low Value Inactive",
        )
        .otherwise("Other / Developing"),
    )
