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

PAYMENTS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("payment_sequential", IntegerType(), nullable=False),
        StructField("payment_type", StringType(), nullable=True),
        StructField("payment_installments", IntegerType(), nullable=True),
        StructField("payment_value", DoubleType(), nullable=True),
    ]
)


def load_payments(spark: SparkSession) -> DataFrame:
    """Load Olist order payments into a Spark DataFrame."""
    path = RAW_DATA_DIR / "olist_order_payments_dataset.csv"

    if not path.exists():
        raise FileNotFoundError(f"Payments dataset not found: {path}")

    return spark.read.csv(
        str(path),
        header=True,
        schema=PAYMENTS_SCHEMA,
    )
