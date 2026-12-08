from pathlib import Path

from pyspark.sql import DataFrame, SparkSession


def read_csv(
    spark: SparkSession,
    path: str | Path,
    *,
    header: bool = True,
    infer_schema: bool = True,
) -> DataFrame:
    """Read a CSV file into a Spark DataFrame."""
    return spark.read.option("header", header).option("inferSchema", infer_schema).csv(str(path))


def read_parquet(
    spark: SparkSession,
    path: str | Path,
) -> DataFrame:
    """Read a Parquet file into a Spark DataFrame."""
    return spark.read.parquet(str(path))
