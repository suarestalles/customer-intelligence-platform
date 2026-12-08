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

PRODUCTS_SCHEMA = StructType(
    [
        StructField("product_id", StringType(), nullable=False),
        StructField("product_category_name", StringType(), nullable=True),
        StructField("product_name_lenght", IntegerType(), nullable=True),
        StructField("product_description_lenght", IntegerType(), nullable=True),
        StructField("product_photos_qty", IntegerType(), nullable=True),
        StructField("product_weight_g", IntegerType(), nullable=True),
        StructField("product_length_cm", IntegerType(), nullable=True),
        StructField("product_height_cm", IntegerType(), nullable=True),
        StructField("product_width_cm", IntegerType(), nullable=True),
    ]
)


def load_products(spark: SparkSession) -> DataFrame:
    """Load Olist products into a Spark DataFrame."""
    path = RAW_DATA_DIR / "olist_products_dataset.csv"

    if not path.exists():
        raise FileNotFoundError(f"Products dataset not found: {path}")

    return spark.read.csv(
        str(path),
        header=True,
        schema=PRODUCTS_SCHEMA,
    )
