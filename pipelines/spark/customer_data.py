from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import (
    IntegerType,
    StringType,
    StructField,
    StructType,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "external" / "olist" / "raw"


CUSTOMERS_SCHEMA = StructType(
    [
        StructField("customer_id", StringType(), nullable=False),
        StructField("customer_unique_id", StringType(), nullable=False),
        StructField("customer_zip_code_prefix", IntegerType(), nullable=True),
        StructField("customer_city", StringType(), nullable=True),
        StructField("customer_state", StringType(), nullable=True),
    ]
)


def load_customers(spark: SparkSession) -> DataFrame:
    """Load Olist customer data into a Spark DataFrame."""
    customers_path = RAW_DATA_DIR / "olist_customers_dataset.csv"

    if not customers_path.exists():
        raise FileNotFoundError(f"Customers dataset not found: {customers_path}")

    return spark.read.csv(
        str(customers_path),
        header=True,
        schema=CUSTOMERS_SCHEMA,
    )
