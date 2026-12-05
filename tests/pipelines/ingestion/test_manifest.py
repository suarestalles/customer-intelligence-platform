import hashlib
import json
from pathlib import Path

import pytest

from pipelines.ingestion.manifest import DatasetManifest
from pipelines.ingestion.models import DatasetFile


@pytest.fixture
def dataset_file() -> DatasetFile:
    return DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer data",
    )


def test_manifest_creates_metadata_file(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    file_path = tmp_path / "customers.csv"
    file_path.write_text("customer_id,name\n1,Ana\n", encoding="utf-8")

    manifest_path = tmp_path / "metadata.json"
    manifest = DatasetManifest(manifest_path, "olist")

    manifest.record_file(dataset_file, file_path, "csv")

    assert manifest_path.exists()

    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert data["dataset"] == "olist"
    assert "updated_at" in data
    assert "customers.csv" in data["files"]


def test_manifest_records_file_metadata(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    content = b"customer_id,name\n1,Ana\n"
    file_path = tmp_path / "customers.csv"
    file_path.write_bytes(content)

    manifest_path = tmp_path / "metadata.json"
    manifest = DatasetManifest(manifest_path, "olist")

    manifest.record_file(dataset_file, file_path, "csv")

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    metadata = data["files"]["customers.csv"]

    assert metadata["source_url"] == dataset_file.url
    assert metadata["format"] == "csv"
    assert metadata["size_bytes"] == len(content)
    assert metadata["sha256"] == hashlib.sha256(content).hexdigest()
    assert metadata["ingested_at"]


def test_manifest_preserves_previous_file_records(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    first_file = tmp_path / "customers.csv"
    first_file.write_text("customer_id\n1\n", encoding="utf-8")

    second_file = tmp_path / "orders.csv"
    second_file.write_text("order_id\n1\n", encoding="utf-8")

    manifest = DatasetManifest(tmp_path / "metadata.json", "olist")

    manifest.record_file(dataset_file, first_file, "csv")

    second_dataset_file = DatasetFile(
        name="orders.csv",
        url="https://example.com/orders.csv",
        description="Order data",
    )

    manifest.record_file(second_dataset_file, second_file, "csv")

    data = json.loads((tmp_path / "metadata.json").read_text(encoding="utf-8"))

    assert set(data["files"]) == {"customers.csv", "orders.csv"}


def test_manifest_updates_existing_file_record(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    file_path = tmp_path / "customers.csv"
    manifest_path = tmp_path / "metadata.json"
    manifest = DatasetManifest(manifest_path, "olist")

    file_path.write_text("customer_id\n1\n", encoding="utf-8")
    manifest.record_file(dataset_file, file_path, "csv")

    first_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()

    file_path.write_text("customer_id\n2\n", encoding="utf-8")
    manifest.record_file(dataset_file, file_path, "csv")

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    updated_metadata = data["files"]["customers.csv"]

    assert updated_metadata["sha256"] != first_hash
    assert updated_metadata["sha256"] == hashlib.sha256(file_path.read_bytes()).hexdigest()


def test_manifest_rejects_different_dataset(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    manifest_path = tmp_path / "metadata.json"
    manifest_path.write_text(
        json.dumps({"dataset": "another_dataset", "files": {}}),
        encoding="utf-8",
    )

    file_path = tmp_path / "customers.csv"
    file_path.write_text("customer_id\n1\n", encoding="utf-8")

    manifest = DatasetManifest(manifest_path, "olist")

    with pytest.raises(ValueError, match="different dataset"):
        manifest.record_file(dataset_file, file_path, "csv")


def test_manifest_rejects_invalid_json(
    tmp_path: Path,
    dataset_file: DatasetFile,
) -> None:
    manifest_path = tmp_path / "metadata.json"
    manifest_path.write_text("{invalid json", encoding="utf-8")

    file_path = tmp_path / "customers.csv"
    file_path.write_text("customer_id\n1\n", encoding="utf-8")

    manifest = DatasetManifest(manifest_path, "olist")

    with pytest.raises(ValueError, match="Could not read"):
        manifest.record_file(dataset_file, file_path, "csv")
