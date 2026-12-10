"""Batch inference for customer clustering using the MLflow Model Registry."""

from typing import Any

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow import MlflowClient

from pipelines.ml.customer_clustering_mlops import (
    MODEL_NAME,
    TRACKING_URI,
)
from pipelines.ml.customer_clustering_persistence import (
    persist_customer_clusters,
)
from pipelines.ml.customer_clustering_pipeline import FEATURE_COLUMNS
from pipelines.warehouse.database_config import Database

MODEL_ALIAS = "candidate"


def run_customer_clustering_batch(
    customers: pd.DataFrame,
    database: Database,
) -> dict[str, Any]:
    """Load the registered candidate, predict clusters, and persist results."""
    if customers.empty:
        raise ValueError("Cannot run clustering inference on an empty dataset.")

    required_columns = {"customer_unique_id", *FEATURE_COLUMNS}
    missing_columns = required_columns - set(customers.columns)

    if missing_columns:
        raise ValueError(f"Missing required customer columns: {sorted(missing_columns)}")

    if customers["customer_unique_id"].isna().any():
        raise ValueError("Customer identifiers cannot contain null values.")

    if customers["customer_unique_id"].duplicated().any():
        raise ValueError("Customer identifiers must be unique.")

    model_input = customers.loc[:, FEATURE_COLUMNS].astype("float64")

    mlflow.set_tracking_uri(TRACKING_URI)

    client = MlflowClient(tracking_uri=TRACKING_URI)

    registered_version = client.get_model_version_by_alias(
        name=MODEL_NAME,
        alias=MODEL_ALIAS,
    )

    version = str(registered_version.version)
    run_id = str(registered_version.run_id)

    if not version:
        raise RuntimeError("The candidate model has no registered version.")

    model_uri = f"models:/{MODEL_NAME}/{version}"

    model = mlflow.sklearn.load_model(model_uri)

    predictions = np.asarray(model.predict(model_input))

    if predictions.ndim != 1:
        raise RuntimeError("The clustering model returned invalid predictions.")

    if len(predictions) != len(customers):
        raise RuntimeError("The number of predictions does not match the customer count.")

    if not np.issubdtype(predictions.dtype, np.integer):
        raise RuntimeError("The clustering model returned non-integer labels.")

    if (predictions < 0).any():
        raise RuntimeError("The clustering model returned negative cluster labels.")

    persisted_count = persist_customer_clusters(
        customers=customers,
        predictions=predictions,
        model_version=version,
        model_run_id=run_id,
        database=database,
    )

    return {
        "status": "success",
        "model_name": MODEL_NAME,
        "model_alias": MODEL_ALIAS,
        "model_version": version,
        "model_run_id": run_id,
        "model_uri": model_uri,
        "source_table": "dbt_dev.customer_features",
        "customer_count": len(customers),
        "persisted_count": persisted_count,
    }
