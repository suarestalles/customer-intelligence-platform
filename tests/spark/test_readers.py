from pathlib import Path

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]

from pipelines.spark.readers import read_csv, read_parquet
from pipelines.spark.session import create_spark_session


def test_read_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "customers.csv"
    csv_path.write_text(
        "customer_id,age\n1,30\n2,25\n",
        encoding="utf-8",
    )

    spark = create_spark_session(
        app_name="SparkCSVReaderTest",
        master="local[2]",
    )

    try:
        df = read_csv(spark, csv_path)

        assert df.count() == 2
        assert df.columns == ["customer_id", "age"]
        assert df.schema["customer_id"].dataType.simpleString() == "int"
    finally:
        spark.stop()


def test_read_parquet(tmp_path: Path) -> None:
    parquet_path = tmp_path / "customers.parquet"

    # Cria um arquivo Parquet de teste sem depender do Hadoop.
    table = pa.table(
        {
            "customer_id": [1, 2],
            "name": ["Alice", "Bob"],
        }
    )
    pq.write_table(table, parquet_path)

    spark = create_spark_session(
        app_name="SparkParquetReaderTest",
        master="local[2]",
    )

    try:
        df = read_parquet(spark, str(parquet_path))

        assert df.count() == 2
        assert df.columns == ["customer_id", "name"]

        rows = df.orderBy("customer_id").collect()

        assert rows[0]["name"] == "Alice"
        assert rows[1]["name"] == "Bob"
    finally:
        spark.stop()
