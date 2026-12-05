import logging
import time
from collections.abc import Iterator
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Protocol, cast

import httpx2

from pipelines.ingestion.exceptions import (
    DatasetDownloadError,
    DatasetValidationError,
)
from pipelines.ingestion.manifest import DatasetManifest
from pipelines.ingestion.models import Dataset, DatasetFile
from pipelines.ingestion.validator import DatasetFormat, DatasetValidator
from pipelines.ingestion.workspace import DatasetWorkspace

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class HttpResponse(Protocol):
    status_code: int

    def raise_for_status(self) -> None: ...

    def iter_bytes(self) -> Iterator[bytes]: ...


class HttpClient(Protocol):
    @property
    def is_closed(self) -> bool: ...

    def stream(
        self,
        method: str,
        url: str | httpx2.URL,
    ) -> AbstractContextManager[HttpResponse, Any]: ...

    def close(self) -> None: ...


class DatasetDownloader:
    def __init__(
        self,
        validator: DatasetValidator | None = None,
        timeout: float = 60.0,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        if max_retries < 0:
            raise ValueError("Max retries cannot be negative.")

        if retry_delay < 0:
            raise ValueError("Retry delay cannot be negative.")

        self.client = cast(
            HttpClient,
            httpx2.Client(
                timeout=httpx2.Timeout(timeout, connect=min(timeout, 10.0)),
                follow_redirects=True,
            ),
        )
        self.validator = validator or DatasetValidator()
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    def __enter__(self) -> "DatasetDownloader":
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        if not self.client.is_closed:
            self.client.close()

    def download(
        self,
        dataset: Dataset,
        workspace: DatasetWorkspace,
        overwrite: bool = False,
    ) -> None:
        logger.info("Starting dataset ingestion: %s", dataset.name)

        workspace.create()
        manifest = DatasetManifest(
            path=workspace.metadata,
            dataset_name=dataset.name,
        )
        total_files = len(dataset.files)

        for step, dataset_file in enumerate(dataset.files, start=1):
            if not dataset_file.url.startswith(("http://", "https://")):
                raise DatasetDownloadError(f"Invalid URL for file: {dataset_file.name}")

            destination = workspace.raw / dataset_file.name

            logger.info(
                "[%s/%s] Processing %s",
                step,
                total_files,
                dataset_file.name,
            )

            self._download_file(
                dataset_file=dataset_file,
                destination=destination,
                file_format=dataset.format,
                overwrite=overwrite,
            )

            manifest.record_file(
                dataset_file=dataset_file,
                file_path=destination,
                file_format=dataset.format,
            )

        logger.info("Dataset ingestion finished: %s", dataset.name)

    def _download_file(
        self,
        dataset_file: DatasetFile,
        destination: Path,
        file_format: DatasetFormat,
        overwrite: bool = False,
    ) -> None:
        if destination.exists() and not overwrite:
            try:
                self.validator.validate(
                    dataset_file,
                    destination,
                    file_format=file_format,
                )
            except DatasetValidationError:
                logger.warning(
                    "Existing file %s is invalid. Downloading again.",
                    destination.name,
                )
            else:
                logger.info(
                    "%s already exists and is valid. Skipping.",
                    destination.name,
                )
                return

        logger.info("Downloading %s", destination.name)

        temporary_destination = destination.with_name(
            f".{destination.stem}.part{destination.suffix}"
        )

        for attempt in range(self.max_retries + 1):
            temporary_destination.unlink(missing_ok=True)

            try:
                should_retry = False

                with self.client.stream("GET", dataset_file.url) as response:
                    if response.status_code in RETRYABLE_STATUS_CODES:
                        should_retry = True
                    else:
                        response.raise_for_status()

                        with temporary_destination.open("wb") as file:
                            for chunk in response.iter_bytes():
                                file.write(chunk)

                if should_retry:
                    if attempt < self.max_retries:
                        self._wait_before_retry(attempt, dataset_file)
                        continue

                    raise DatasetDownloadError(
                        f"HTTP {response.status_code} while downloading "
                        f"{dataset_file.url} after {self.max_retries + 1} attempts."
                    )

                self.validator.validate(
                    dataset_file,
                    temporary_destination,
                    file_format=file_format,
                )

                temporary_destination.replace(destination)

                logger.info("Finished downloading %s", destination.name)
                return

            except httpx2.TransportError as exc:
                temporary_destination.unlink(missing_ok=True)

                if attempt < self.max_retries:
                    self._wait_before_retry(attempt, dataset_file)
                    continue

                raise DatasetDownloadError(
                    f"Network failure downloading {dataset_file.url} "
                    f"after {self.max_retries + 1} attempts."
                ) from exc

            except httpx2.HTTPError as exc:
                temporary_destination.unlink(missing_ok=True)

                raise DatasetDownloadError(f"HTTP failure downloading {dataset_file.url}") from exc

            except (DatasetValidationError, OSError):
                temporary_destination.unlink(missing_ok=True)
                raise

    def _wait_before_retry(
        self,
        attempt: int,
        dataset_file: DatasetFile,
    ) -> None:
        delay = self.retry_delay * (2**attempt)

        logger.warning(
            "Retrying download of %s in %.1f seconds (attempt %s/%s).",
            dataset_file.name,
            delay,
            attempt + 2,
            self.max_retries + 1,
        )

        time.sleep(delay)
