"""Prefect flow for operational customer clustering batch inference."""

from typing import Any

import pandas as pd
from prefect import flow, get_run_logger, task

from pipelines.ml.customer_clustering_batch import (
    run_customer_clustering_batch,
)
from pipelines.ml.customer_clustering_mlops import (
    DATABASE_PATH,
    load_customer_features,
)
from pipelines.warehouse.database_config import Database


@task(name="load-customer-clustering-features")
def load_batch_customers() -> pd.DataFrame:
    """Load the latest customer features from the analytics warehouse."""
    return load_customer_features()


@task(name="run-customer-clustering-batch-inference")
def execute_batch_inference(
    customers: pd.DataFrame,
) -> dict[str, Any]:
    """Run registered model inference and persist predictions."""
    database = Database(DATABASE_PATH)

    return run_customer_clustering_batch(
        customers=customers,
        database=database,
    )


@flow(
    name="customer-clustering-batch",
    log_prints=True,
)
def customer_clustering_batch_flow() -> dict[str, Any]:
    """Execute operational clustering inference without model retraining."""
    logger = get_run_logger()

    logger.info("Starting customer clustering batch inference.")

    customers = load_batch_customers()

    logger.info("Loaded %s customers for inference.", len(customers))

    result = execute_batch_inference(customers)

    logger.info(
        "Persisted %s customer cluster assignments using model version %s.",
        result["persisted_count"],
        result["model_version"],
    )

    logger.info("Customer clustering batch completed successfully.")

    return result


if __name__ == "__main__":
    customer_clustering_batch_flow()
