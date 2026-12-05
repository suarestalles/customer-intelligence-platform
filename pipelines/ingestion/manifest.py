import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pipelines.ingestion.models import DatasetFile
from pipelines.ingestion.validator import DatasetFormat


class DatasetManifest:
    def __init__(self, path: Path, dataset_name: str) -> None:
        self.path = path
        self.dataset_name = dataset_name

    def record_file(
        self,
        dataset_file: DatasetFile,
        file_path: Path,
        file_format: DatasetFormat,
    ) -> None:
        manifest = self._load()

        files = manifest["files"]
        if not isinstance(files, dict):
            raise ValueError("Invalid manifest: 'files' must be an object.")

        files[dataset_file.name] = {
            "source_url": dataset_file.url,
            "format": file_format,
            "size_bytes": file_path.stat().st_size,
            "sha256": self._calculate_checksum(file_path),
            "ingested_at": datetime.now(UTC).isoformat(),
        }

        manifest["updated_at"] = datetime.now(UTC).isoformat()

        self._save(manifest)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {
                "dataset": self.dataset_name,
                "updated_at": None,
                "files": {},
            }

        try:
            with self.path.open("r", encoding="utf-8") as file:
                manifest = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not read ingestion manifest: {self.path}") from exc

        if not isinstance(manifest, dict):
            raise ValueError("Invalid manifest: root must be an object.")

        if manifest.get("dataset") != self.dataset_name:
            raise ValueError("Manifest belongs to a different dataset.")

        if not isinstance(manifest.get("files"), dict):
            raise ValueError("Invalid manifest: 'files' must be an object.")

        return manifest

    def _save(self, manifest: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        temporary_path = self.path.with_name(f".{self.path.name}.tmp")

        try:
            temporary_path.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(self.path)
        finally:
            temporary_path.unlink(missing_ok=True)

    @staticmethod
    def _calculate_checksum(file_path: Path) -> str:
        checksum = hashlib.sha256()

        with file_path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                checksum.update(chunk)

        return checksum.hexdigest()
