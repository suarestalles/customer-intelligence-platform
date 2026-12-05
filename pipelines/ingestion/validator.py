import csv
from pathlib import Path
from typing import Literal

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]

from pipelines.ingestion.exceptions import DatasetValidationError
from pipelines.ingestion.models import DatasetFile

DatasetFormat = Literal["csv", "parquet"]


class DatasetValidator:
    def validate(
        self,
        dataset_file: DatasetFile,
        file_path: Path,
        file_format: DatasetFormat = "csv",
    ) -> None:
        self._validate_file(dataset_file, file_path)
        self._validate_extension(file_path, file_format)

        if file_format == "csv":
            self._validate_csv(file_path)
        elif file_format == "parquet":
            self._validate_parquet(file_path)
        else:
            raise DatasetValidationError(f"Unsupported file format: {file_format}")

    def _validate_file(
        self,
        dataset_file: DatasetFile,
        file_path: Path,
    ) -> None:
        if not file_path.exists():
            raise DatasetValidationError(f"File '{file_path.name}' does not exist.")

        if not file_path.is_file():
            raise DatasetValidationError(f"Path '{file_path}' is not a file.")

        try:
            actual_size = file_path.stat().st_size
        except OSError as exc:
            raise DatasetValidationError(f"Could not inspect file '{file_path.name}'.") from exc

        if actual_size == 0:
            raise DatasetValidationError(f"File '{file_path.name}' is empty.")

        if dataset_file.size_bytes is not None and actual_size != dataset_file.size_bytes:
            raise DatasetValidationError(
                f"Unexpected size for '{file_path.name}': "
                f"expected {dataset_file.size_bytes} bytes, "
                f"got {actual_size} bytes."
            )

    def _validate_extension(
        self,
        file_path: Path,
        file_format: DatasetFormat,
    ) -> None:
        expected_extension = f".{file_format}"

        if file_path.suffix.lower() != expected_extension:
            raise DatasetValidationError(
                f"Invalid extension for '{file_path.name}': expected '{expected_extension}'."
            )

    def _validate_csv(self, file_path: Path) -> None:
        try:
            with file_path.open(
                "r",
                encoding="utf-8-sig",
                newline="",
            ) as csv_file:
                reader = csv.reader(csv_file, strict=True)
                headers = next(reader, None)

                if not headers:
                    raise DatasetValidationError(f"CSV file '{file_path.name}' has no header.")

                normalized_headers = [header.strip() for header in headers]

                if any(not header for header in normalized_headers):
                    raise DatasetValidationError(
                        f"CSV file '{file_path.name}' contains empty column names."
                    )

                if len(set(normalized_headers)) != len(normalized_headers):
                    raise DatasetValidationError(
                        f"CSV file '{file_path.name}' contains duplicate column names."
                    )

                for row in reader:
                    if not row:
                        continue

                    if len(row) != len(headers):
                        raise DatasetValidationError(
                            f"Invalid number of columns in '{file_path.name}' "
                            f"at line {reader.line_num}: "
                            f"expected {len(headers)}, got {len(row)}."
                        )

        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            raise DatasetValidationError(
                f"Could not validate CSV file '{file_path.name}': {exc}"
            ) from exc

    def _validate_parquet(self, file_path: Path) -> None:
        try:
            parquet_file = pq.ParquetFile(file_path)
            metadata = parquet_file.metadata

            if metadata.num_columns == 0:
                raise DatasetValidationError(f"Parquet file '{file_path.name}' has no columns.")

        except (OSError, pa.ArrowException, ValueError) as exc:
            raise DatasetValidationError(
                f"Could not validate Parquet file '{file_path.name}': {exc}"
            ) from exc
