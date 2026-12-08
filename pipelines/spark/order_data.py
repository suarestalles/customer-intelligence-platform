from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import (
    StringType,
    StructField,
    StructType,
    TimestampType,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "external" / "olist" / "raw"

ORDERS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("customer_id", StringType(), nullable=False),
        StructField("order_status", StringType(), nullable=True),
        StructField(
            "order_purchase_timestamp",
            TimestampType(),
            nullable=True,
        ),
        StructField(
            "order_approved_at",
            TimestampType(),
            nullable=True,
        ),
        StructField(
            "order_delivered_carrier_date",
            TimestampType(),
            nullable=True,
        ),
        StructField(
            "order_delivered_customer_date",
            TimestampType(),
            nullable=True,
        ),
        StructField(
            "order_estimated_delivery_date",
            TimestampType(),
            nullable=True,
        ),
    ]
)


def load_orders(spark: SparkSession) -> DataFrame:
    """Load Olist orders into a Spark DataFrame."""
    orders_path = RAW_DATA_DIR / "olist_orders_dataset.csv"

    if not orders_path.exists():
        raise FileNotFoundError(f"Orders dataset not found: {orders_path}")

    return spark.read.csv(
        str(orders_path),
        header=True,
        schema=ORDERS_SCHEMA,
        timestampFormat="yyyy-MM-dd HH:mm:ss",
    )
