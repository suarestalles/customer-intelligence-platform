from pipelines.ingestion.registry import DATASETS


def test_olist_dataset_should_exist() -> None:
    dataset = DATASETS["olist"]

    assert dataset.name == "olist"
    assert len(dataset.files) > 0


def test_olist_should_have_customer_file() -> None:
    dataset = DATASETS["olist"]

    filenames = [file.name for file in dataset.files]

    assert "olist_customers_dataset.csv" in filenames
