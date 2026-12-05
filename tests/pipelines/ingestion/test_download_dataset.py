from unittest.mock import MagicMock

import pytest

import scripts.download_dataset as download_dataset


def test_main_downloads_olist_dataset(monkeypatch: pytest.MonkeyPatch) -> None:
    dataset = MagicMock()
    dataset.name = "olist"

    workspace = MagicMock()
    manager = MagicMock()
    manager.get.return_value = dataset
    manager.workspace.return_value = workspace

    downloader = MagicMock()
    downloader.__enter__.return_value = downloader

    monkeypatch.setattr(
        download_dataset,
        "DatasetManager",
        lambda: manager,
    )
    monkeypatch.setattr(
        download_dataset,
        "DatasetDownloader",
        lambda: downloader,
    )

    download_dataset.main()

    manager.get.assert_called_once_with("olist")
    manager.workspace.assert_called_once_with("olist")
    downloader.__enter__.assert_called_once_with()
    downloader.download.assert_called_once_with(dataset, workspace)
    downloader.__exit__.assert_called_once()
