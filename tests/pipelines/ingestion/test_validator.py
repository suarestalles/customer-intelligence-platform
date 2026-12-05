import csv
from pathlib import Path

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]
import pytest

from pipelines.ingestion.exceptions import DatasetValidationError
from pipelines.ingestion.models import DatasetFile
from pipelines.ingestion.validator import DatasetValidator


@pytest.fixture
def validator() -> DatasetValidator:
    return DatasetValidator()


def create_dataset_file(
    name: str = "customers.csv",
    size_bytes: int | None = None,
) -> DatasetFile:
    return DatasetFile(
        name=name,
        url="https://example.com/customers.csv",
        description="Customer dataset",
        size_bytes=size_bytes,
    )


def test_validate_accepts_valid_csv(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"

    with file_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["customer_id", "name"])
        writer.writerow(["1", "Ana"])
        writer.writerow(["2", "John"])

    validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_missing_file(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"

    with pytest.raises(DatasetValidationError, match="does not exist"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_directory(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    directory = tmp_path / "customers.csv"
    directory.mkdir()

    with pytest.raises(DatasetValidationError, match="is not a file"):
        validator.validate(create_dataset_file(), directory)


def test_validate_rejects_empty_file(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.touch()

    with pytest.raises(DatasetValidationError, match="is empty"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_unexpected_file_size(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.write_text("customer_id,name\n1,Ana\n", encoding="utf-8")

    dataset_file = create_dataset_file(size_bytes=100)

    with pytest.raises(DatasetValidationError, match="Unexpected size"):
        validator.validate(dataset_file, file_path)


def test_validate_rejects_invalid_extension(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.txt"
    file_path.write_text("customer_id,name\n1,Ana\n", encoding="utf-8")

    with pytest.raises(DatasetValidationError, match="Invalid extension"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_csv_with_empty_column_name(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.write_text("customer_id,,name\n1,123,Ana\n", encoding="utf-8")

    with pytest.raises(DatasetValidationError, match="empty column names"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_csv_with_duplicate_columns(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.write_text(
        "customer_id,name,name\n1,Ana,Ana Silva\n",
        encoding="utf-8",
    )

    with pytest.raises(DatasetValidationError, match="duplicate column names"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_rejects_csv_with_inconsistent_columns(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.write_text(
        "customer_id,name\n1,Ana\n2,John,Extra\n",
        encoding="utf-8",
    )

    with pytest.raises(DatasetValidationError, match="Invalid number of columns"):
        validator.validate(create_dataset_file(), file_path)


def test_validate_accepts_valid_parquet(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.parquet"

    table = pa.table(
        {
            "customer_id": [1, 2],
            "name": ["Ana", "John"],
        }
    )
    pq.write_table(table, file_path)

    dataset_file = create_dataset_file(name="customers.parquet")

    validator.validate(dataset_file, file_path, file_format="parquet")


def test_validate_rejects_invalid_parquet(
    validator: DatasetValidator,
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "customers.parquet"
    file_path.write_text("This is not a Parquet file.", encoding="utf-8")

    dataset_file = create_dataset_file(name="customers.parquet")

    with pytest.raises(DatasetValidationError, match="Could not validate Parquet"):
        validator.validate(dataset_file, file_path, file_format="parquet")
