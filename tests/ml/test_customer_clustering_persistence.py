from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipelines.ml.customer_clustering_persistence import (
    persist_customer_clusters,
)
from pipelines.warehouse.database_config import Database


def test_persist_customer_clusters_should_save_predictions(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_clusters.duckdb")

    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_b", "customer_c"],
        }
    )

    predictions = np.array([0, 2, 1])

    persisted_count = persist_customer_clusters(
        customers=customers,
        predictions=predictions,
        model_version="2",
        model_run_id="run-123",
        database=database,
    )

    assert persisted_count == 3

    rows = database.query("""
        SELECT
            customer_unique_id,
            cluster_id,
            model_name,
            model_version,
            model_alias,
            model_run_id,
            inference_timestamp,
            batch_id,
            source_table
        FROM analytics.customer_clusters
        ORDER BY customer_unique_id
    """)

    assert len(rows) == 3

    assert rows[0][0] == "customer_a"
    assert rows[0][1] == 0
    assert rows[1][0] == "customer_b"
    assert rows[1][1] == 2
    assert rows[2][0] == "customer_c"
    assert rows[2][1] == 1

    for row in rows:
        assert row[2] == "customer-clustering-kmeans"
        assert row[3] == "2"
        assert row[4] == "candidate"
        assert row[5] == "run-123"
        assert row[6] is not None
        assert row[7] is not None
        assert row[8] == "dbt_dev.customer_features"


def test_persist_customer_clusters_should_replace_previous_snapshot(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_replace_clusters.duckdb")

    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_b"],
        }
    )

    persist_customer_clusters(
        customers,
        np.array([0, 1]),
        "2",
        "run-123",
        database,
    )

    persist_customer_clusters(
        customers,
        np.array([2, 3]),
        "3",
        "run-123",
        database,
    )

    rows = database.query("""
        SELECT customer_unique_id, cluster_id, model_version, model_run_id
        FROM analytics.customer_clusters
        ORDER BY customer_unique_id
    """)

    assert len(rows) == 2
    assert rows[0] == ("customer_a", 2, "3", "run-123")
    assert rows[1] == ("customer_b", 3, "3", "run-123")

    for row in rows:
        assert row[3] == "run-123"


def test_persist_customer_clusters_should_reject_duplicate_customers(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_duplicate_clusters.duckdb")

    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_a"],
        }
    )

    with pytest.raises(ValueError, match="must be unique"):
        persist_customer_clusters(
            customers,
            np.array([0, 1]),
            "2",
            "run-123",
            database,
        )


def test_persist_customer_clusters_should_reject_prediction_count_mismatch(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_mismatch_clusters.duckdb")

    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_b"],
        }
    )

    with pytest.raises(ValueError, match="must match customer count"):
        persist_customer_clusters(
            customers,
            np.array([0]),
            "2",
            "run-123",
            database,
        )
