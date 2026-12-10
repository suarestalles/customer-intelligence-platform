from pathlib import Path
from unittest.mock import Mock

import mlflow
import numpy as np
import pandas as pd
import pytest

import pipelines.ml.customer_clustering_batch as batch
from pipelines.ml.customer_clustering_mlops import MODEL_NAME
from pipelines.warehouse.database_config import Database


@pytest.fixture
def customers() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_b", "customer_c"],
            "recency": [15, 180, 450],
            "frequency": [1, 3, 1],
            "monetary": [80.0, 450.0, 120.0],
        }
    )


def test_batch_should_load_candidate_and_persist_predictions(
    customers: pd.DataFrame,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = Database(tmp_path / "batch.duckdb")

    registered_version = Mock()
    registered_version.version = "3"
    registered_version.run_id = "run-123"

    client = Mock()
    client.get_model_version_by_alias.return_value = registered_version

    model = Mock()
    model.predict.return_value = np.array([2, 1, 3])

    monkeypatch.setattr(batch, "MlflowClient", Mock(return_value=client))
    monkeypatch.setattr(mlflow, "set_tracking_uri", Mock())
    monkeypatch.setattr(
        mlflow.sklearn,
        "load_model",
        Mock(return_value=model),
    )

    result = batch.run_customer_clustering_batch(
        customers=customers,
        database=database,
    )

    assert result["status"] == "success"
    assert result["model_version"] == "3"
    assert result["model_run_id"] == "run-123"
    assert result["customer_count"] == 3
    assert result["persisted_count"] == 3

    client.get_model_version_by_alias.assert_called_once_with(
        name=MODEL_NAME,
        alias="candidate",
    )

    mlflow.sklearn.load_model.assert_called_once_with(f"models:/{MODEL_NAME}/3")

    rows = database.query(
        """
        SELECT
            customer_unique_id,
            cluster_id,
            model_version,
            model_run_id
        FROM analytics.customer_clusters
        ORDER BY customer_unique_id
        """
    )

    assert rows == [
        ("customer_a", 2, "3", "run-123"),
        ("customer_b", 1, "3", "run-123"),
        ("customer_c", 3, "3", "run-123"),
    ]


def test_batch_should_reject_empty_customers(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "empty.duckdb")

    customers = pd.DataFrame(
        columns=[
            "customer_unique_id",
            "recency",
            "frequency",
            "monetary",
        ]
    )

    with pytest.raises(ValueError, match="empty dataset"):
        batch.run_customer_clustering_batch(customers, database)


def test_batch_should_reject_missing_features(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "missing.duckdb")

    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a"],
            "recency": [15],
            "frequency": [1],
        }
    )

    with pytest.raises(ValueError, match="Missing required customer columns"):
        batch.run_customer_clustering_batch(customers, database)


def test_batch_should_reject_duplicate_customers(
    customers: pd.DataFrame,
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "duplicate.duckdb")

    duplicated_customers = pd.concat(
        [customers, customers.iloc[[0]]],
        ignore_index=True,
    )

    with pytest.raises(ValueError, match="must be unique"):
        batch.run_customer_clustering_batch(duplicated_customers, database)
