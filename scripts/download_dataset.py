from pipelines.ingestion.downloader import DatasetDownloader
from pipelines.ingestion.manager import DatasetManager


def main() -> None:
    manager = DatasetManager()
    dataset = manager.get("olist")
    workspace = manager.workspace(dataset.name)

    with DatasetDownloader() as downloader:
        downloader.download(dataset, workspace)


if __name__ == "__main__":
    main()
