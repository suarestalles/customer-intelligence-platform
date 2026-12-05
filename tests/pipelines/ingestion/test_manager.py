from pipelines.ingestion.manager import DatasetManager


def test_should_return_registered_dataset() -> None:
    manager = DatasetManager()

    dataset = manager.get("olist")

    assert dataset.name == "olist"
    assert len(dataset.files) > 0


def test_should_list_registered_datasets() -> None:
    manager = DatasetManager()

    datasets = manager.list()

    assert len(datasets) == 1
