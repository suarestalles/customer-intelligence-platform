from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "external" / "olist" / "raw"

ORDER_ITEMS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("order_item_id", IntegerType(), nullable=False),
        StructField("product_id", StringType(), nullable=True),
        StructField("seller_id", StringType(), nullable=True),
        StructField("shipping_limit_date", StringType(), nullable=True),
        StructField("price", DoubleType(), nullable=True),
        StructField("freight_value", DoubleType(), nullable=True),
    ]
)


def load_order_items(spark: SparkSession) -> DataFrame:
    """Load Olist order items into a Spark DataFrame."""
    path = RAW_DATA_DIR / "olist_order_items_dataset.csv"

    if not path.exists():
        raise FileNotFoundError(f"Order items dataset not found: {path}")

    return spark.read.csv(
        str(path),
        header=True,
        schema=ORDER_ITEMS_SCHEMA,
        timestampFormat="yyyy-MM-dd HH:mm:ss",
    )
