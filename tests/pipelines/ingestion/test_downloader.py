import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx2
import pytest

from pipelines.ingestion.downloader import DatasetDownloader
from pipelines.ingestion.exceptions import DatasetDownloadError
from pipelines.ingestion.models import Dataset, DatasetFile
from pipelines.ingestion.workspace import DatasetWorkspace

VALID_CSV = b"customer_id,name\n1,Ana\n2,John\n"


class FakeResponse:
    def __init__(
        self,
        content: bytes = VALID_CSV,
        status_code: int = 200,
    ) -> None:
        self.content = content
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx2.HTTPError(f"Simulated HTTP error: {self.status_code}")

    def iter_bytes(self) -> Iterator[bytes]:
        yield self.content


class FakeClient:
    def __init__(
        self,
        responses: list[FakeResponse] | None = None,
        exceptions: list[Exception | None] | None = None,
    ) -> None:
        self.responses = responses or [FakeResponse()]
        self.exceptions = exceptions or []
        self.calls = 0
        self.is_closed = False

    @contextmanager
    def stream(
        self,
        method: str,
        url: str | httpx2.URL,
    ) -> Iterator[FakeResponse]:
        call_index = self.calls
        self.calls += 1

        if call_index < len(self.exceptions):
            exception = self.exceptions[call_index]

            if exception is not None:
                raise exception

        response_index = min(call_index, len(self.responses) - 1)
        yield self.responses[response_index]

    def close(self) -> None:
        self.is_closed = True


def test_downloader_retries_after_connection_failure(
    tmp_path: Path,
) -> None:
    dataset_file = DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer data",
    )
    dataset = Dataset(
        name="olist",
        description="Olist dataset",
        files=(dataset_file,),
    )
    workspace = DatasetWorkspace("olist", base_path=tmp_path)

    downloader = DatasetDownloader(max_retries=1, retry_delay=0)
    fake_client = FakeClient(
        exceptions=[
            httpx2.ConnectError("Simulated connection failure"),
            None,
        ]
    )
    downloader.client = fake_client

    downloader.download(dataset, workspace)

    destination = workspace.raw / dataset_file.name

    assert fake_client.calls == 2
    assert destination.exists()
    assert destination.read_bytes() == VALID_CSV
    assert workspace.metadata.exists()
    assert not list(workspace.raw.glob("*.part.csv"))


def create_dataset() -> Dataset:
    dataset_file = DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer dataset",
    )

    return Dataset(
        name="test_dataset",
        description="Test dataset",
        files=(dataset_file,),
    )


def test_workspace_creates_raw_directory(tmp_path: Path) -> None:
    workspace = DatasetWorkspace("olist", tmp_path)

    workspace.create()

    assert workspace.raw.exists()


def test_downloader_downloads_valid_file(tmp_path: Path) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)
    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    downloader.download(dataset, workspace)

    destination = workspace.raw / "customers.csv"

    assert destination.exists()
    assert destination.read_bytes() == VALID_CSV
    assert fake_client.calls == 1
    assert not list(workspace.raw.glob("*.part.csv"))


def test_downloader_skips_existing_valid_file(tmp_path: Path) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)
    workspace.create()

    destination = workspace.raw / "customers.csv"
    destination.write_bytes(VALID_CSV)

    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    downloader.download(dataset, workspace)

    assert destination.read_bytes() == VALID_CSV
    assert fake_client.calls == 0


def test_downloader_redownloads_existing_invalid_file(tmp_path: Path) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)
    workspace.create()

    destination = workspace.raw / "customers.csv"
    destination.write_text(
        "customer_id,name\n1,Ana,extra\n",
        encoding="utf-8",
    )

    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    downloader.download(dataset, workspace)

    assert destination.read_bytes() == VALID_CSV
    assert fake_client.calls == 1


def test_downloader_removes_temporary_file_after_http_failure(
    tmp_path: Path,
) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)

    downloader = DatasetDownloader(max_retries=0)
    fake_client = FakeClient(responses=[FakeResponse(status_code=404)])
    downloader.client = fake_client

    with pytest.raises(DatasetDownloadError):
        downloader.download(dataset, workspace)

    destination = workspace.raw / "customers.csv"
    temporary_file = workspace.raw / ".customers.part.csv"

    assert not destination.exists()
    assert not temporary_file.exists()
    assert fake_client.calls == 1


def test_downloader_preserves_existing_file_after_http_failure(
    tmp_path: Path,
) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)
    workspace.create()

    destination = workspace.raw / "customers.csv"
    previous_content = b"customer_id,name\n10,Previous\n"
    destination.write_bytes(previous_content)

    downloader = DatasetDownloader(max_retries=0)
    fake_client = FakeClient(responses=[FakeResponse(status_code=404)])
    downloader.client = fake_client

    with pytest.raises(DatasetDownloadError):
        downloader.download(dataset, workspace, overwrite=True)

    temporary_file = workspace.raw / ".customers.part.csv"

    assert destination.read_bytes() == previous_content
    assert not temporary_file.exists()


def test_downloader_retries_temporary_http_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)

    downloader = DatasetDownloader(
        max_retries=2,
        retry_delay=1,
    )
    fake_client = FakeClient(
        responses=[
            FakeResponse(status_code=503),
            FakeResponse(status_code=200),
        ]
    )
    downloader.client = fake_client

    sleep_calls: list[float] = []
    monkeypatch.setattr(
        "pipelines.ingestion.downloader.time.sleep",
        sleep_calls.append,
    )

    downloader.download(dataset, workspace)

    destination = workspace.raw / "customers.csv"

    assert destination.exists()
    assert destination.read_bytes() == VALID_CSV
    assert fake_client.calls == 2
    assert sleep_calls == [1]


def test_downloader_does_not_retry_permanent_http_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = create_dataset()
    workspace = DatasetWorkspace(dataset.name, tmp_path)

    downloader = DatasetDownloader(
        max_retries=3,
        retry_delay=1,
    )
    fake_client = FakeClient(responses=[FakeResponse(status_code=404)])
    downloader.client = fake_client

    sleep_calls: list[float] = []
    monkeypatch.setattr(
        "pipelines.ingestion.downloader.time.sleep",
        sleep_calls.append,
    )

    with pytest.raises(DatasetDownloadError):
        downloader.download(dataset, workspace)

    assert fake_client.calls == 1
    assert sleep_calls == []


def test_downloader_rejects_invalid_retry_configuration() -> None:
    with pytest.raises(ValueError, match="Timeout"):
        DatasetDownloader(timeout=0)

    with pytest.raises(ValueError, match="Max retries"):
        DatasetDownloader(max_retries=-1)

    with pytest.raises(ValueError, match="Retry delay"):
        DatasetDownloader(retry_delay=-1)


def test_downloader_closes_client_when_context_exits() -> None:
    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    with downloader:
        assert not fake_client.is_closed

    assert fake_client.is_closed


def test_downloader_close_is_idempotent() -> None:
    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    downloader.close()
    downloader.close()

    assert fake_client.is_closed


def test_downloader_creates_manifest_after_download(
    tmp_path: Path,
) -> None:
    dataset_file = DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer data",
    )
    dataset = Dataset(
        name="olist",
        description="Olist dataset",
        files=(dataset_file,),
    )
    workspace = DatasetWorkspace("olist", base_path=tmp_path)

    downloader = DatasetDownloader()
    downloader.client = FakeClient()

    downloader.download(dataset, workspace)

    manifest_data = json.loads(workspace.metadata.read_text(encoding="utf-8"))

    metadata = manifest_data["files"]["customers.csv"]

    assert manifest_data["dataset"] == "olist"
    assert metadata["source_url"] == dataset_file.url
    assert metadata["format"] == "csv"
    assert metadata["size_bytes"] == len(VALID_CSV)
    assert metadata["sha256"]
    assert metadata["ingested_at"]


def test_downloader_updates_manifest_for_existing_valid_file(
    tmp_path: Path,
) -> None:
    dataset_file = DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer data",
    )
    dataset = Dataset(
        name="olist",
        description="Olist dataset",
        files=(dataset_file,),
    )
    workspace = DatasetWorkspace("olist", base_path=tmp_path)
    workspace.create()

    destination = workspace.raw / dataset_file.name
    destination.write_bytes(VALID_CSV)

    downloader = DatasetDownloader()
    fake_client = FakeClient()
    downloader.client = fake_client

    downloader.download(dataset, workspace)

    manifest_data = json.loads(workspace.metadata.read_text(encoding="utf-8"))

    assert "customers.csv" in manifest_data["files"]
    assert fake_client.calls == 0


class FlakyClient:
    def __init__(self) -> None:
        self.calls = 0
        self.is_closed = False

    @contextmanager
    def stream(self, method: str, url: str) -> Iterator[FakeResponse]:
        self.calls += 1

        if self.calls == 1:
            raise httpx2.ConnectError("Simulated connection failure")

        yield FakeResponse()

    def close(self) -> None:
        self.is_closed = True


def test_downloader_raises_error_after_connection_retries(
    tmp_path: Path,
) -> None:
    dataset_file = DatasetFile(
        name="customers.csv",
        url="https://example.com/customers.csv",
        description="Customer data",
    )
    dataset = Dataset(
        name="olist",
        description="Olist dataset",
        files=(dataset_file,),
    )
    workspace = DatasetWorkspace("olist", base_path=tmp_path)

    downloader = DatasetDownloader(max_retries=2, retry_delay=0)
    fake_client = FakeClient(
        exceptions=[
            httpx2.ConnectError("Simulated connection failure"),
            httpx2.ConnectError("Simulated connection failure"),
            httpx2.ConnectError("Simulated connection failure"),
        ]
    )
    downloader.client = fake_client

    with pytest.raises(DatasetDownloadError, match="Network failure"):
        downloader.download(dataset, workspace)

    assert fake_client.calls == 3
    assert not (workspace.raw / dataset_file.name).exists()
    assert not workspace.metadata.exists()
    assert not list(workspace.raw.glob("*.part.csv"))
