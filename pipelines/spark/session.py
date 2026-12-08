import os
import sys

from pyspark.sql import SparkSession


def create_spark_session(
    app_name: str = "CustomerIntelligencePlatform",
    master: str = "local[*]",
) -> SparkSession:
    """Create or retrieve a Spark session using the current Python interpreter."""
    python_executable = sys.executable

    os.environ["PYSPARK_PYTHON"] = python_executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = python_executable

    return (
        SparkSession.builder.appName(app_name)
        .master(master)
        .config("spark.pyspark.python", python_executable)
        .config("spark.pyspark.driver.python", python_executable)
        .getOrCreate()
    )
