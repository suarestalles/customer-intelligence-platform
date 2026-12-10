"""Persistence layer for customer clustering predictions."""

from datetime import UTC, datetime
from uuid import uuid4

import numpy as np
import pandas as pd

from pipelines.warehouse.database_config import Database

SOURCE_TABLE = "dbt_dev.customer_features"
TARGET_TABLE = "analytics.customer_clusters"
MODEL_ALIAS = "candidate"


def persist_customer_clusters(
    customers: pd.DataFrame,
    predictions: np.ndarray,
    model_version: str,
    model_run_id: str,
    database: Database,
) -> int:
    """Persist the latest customer clustering predictions in DuckDB."""
    if "customer_unique_id" not in customers.columns:
        raise ValueError("Missing required column: customer_unique_id.")

    if customers.empty:
        raise ValueError("Cannot persist predictions for an empty dataset.")

    customer_ids = customers["customer_unique_id"]

    if customer_ids.isna().any():
        raise ValueError("Customer identifiers cannot contain null values.")

    if customer_ids.duplicated().any():
        raise ValueError("Customer identifiers must be unique.")

    if not model_version.strip():
        raise ValueError("Model version cannot be empty.")

    if not model_run_id.strip():
        raise ValueError("Model run ID cannot be empty.")

    labels = np.asarray(predictions)

    if labels.ndim != 1:
        raise ValueError("Predictions must be a one-dimensional array.")

    if len(labels) != len(customers):
        raise ValueError("Prediction count must match customer count.")

    if not np.issubdtype(labels.dtype, np.integer):
        raise ValueError("Cluster predictions must be integers.")

    if (labels < 0).any():
        raise ValueError("Cluster predictions cannot be negative.")

    batch_id = str(uuid4())
    inference_timestamp = datetime.now(UTC)

    batch = pd.DataFrame(
        {
            "customer_unique_id": customer_ids.astype(str).to_numpy(),
            "cluster_id": labels.astype("int64"),
            "model_name": "customer-clustering-kmeans",
            "model_version": model_version,
            "model_alias": MODEL_ALIAS,
            "model_run_id": model_run_id,
            "inference_timestamp": inference_timestamp,
            "batch_id": batch_id,
            "source_table": SOURCE_TABLE,
        }
    )

    with database.connect() as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS analytics")
        connection.register("customer_clusters_batch", batch)
        connection.execute("BEGIN TRANSACTION")

        try:
            connection.execute(
                """
                CREATE OR REPLACE TABLE analytics.customer_clusters AS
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
                FROM customer_clusters_batch
                """
            )

            count_result = connection.execute(
                "SELECT COUNT(*) FROM analytics.customer_clusters"
            ).fetchone()

            if count_result is None:
                raise RuntimeError("Could not retrieve persisted customer count.")

            persisted_count = int(count_result[0])

            if persisted_count != len(customers):
                raise RuntimeError("Persisted customer count does not match input customer count.")

            connection.execute("COMMIT")

        except Exception:
            connection.execute("ROLLBACK")
            raise

        finally:
            connection.unregister("customer_clusters_batch")

    return persisted_count
