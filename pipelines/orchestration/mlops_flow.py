"""Prefect flow for the customer clustering MLOps lifecycle."""

from typing import Any

import pandas as pd
from prefect import flow, get_run_logger, task

from pipelines.ml.customer_clustering_mlops import (
    load_customer_features,
    register_validate_and_promote_candidate,
    train_and_track_customer_clustering,
)


@task(name="load-clustering-features")
def load_clustering_features() -> pd.DataFrame:
    """Load customer features from the analytics warehouse."""
    return load_customer_features()


@task(name="train-and-track-clustering")
def train_and_track_clustering(
    customers: pd.DataFrame,
) -> dict[str, Any]:
    """Train the clustering pipeline and log the MLflow run."""
    return train_and_track_customer_clustering(customers)


@task(name="register-validate-promote-clustering")
def register_validate_promote_clustering(
    model_id: str,
    customers: pd.DataFrame,
) -> dict[str, Any]:
    """Register the model, validate inference, and update its alias."""
    return register_validate_and_promote_candidate(
        model_id=model_id,
        customers=customers,
    )


@flow(
    name="customer-clustering-mlops",
    log_prints=True,
)
def customer_clustering_mlops_flow() -> dict[str, Any]:
    """Run the complete customer clustering model lifecycle."""
    logger = get_run_logger()

    logger.info("Starting customer clustering MLOps lifecycle.")

    customers = load_clustering_features.submit().result()

    logger.info("Loaded %s customers.", len(customers))

    training_result = train_and_track_clustering.submit(customers).result()

    acceptance = training_result["acceptance"]

    logger.info(
        "Candidate acceptance result: %s",
        acceptance["accepted"],
    )

    if not acceptance["accepted"]:
        logger.warning(
            "Candidate rejected. No Registry version was created "
            "and the candidate alias was not changed."
        )

        return {
            "status": "rejected",
            "run_id": training_result["run_id"],
            "model_id": training_result["model_id"],
            "acceptance": acceptance,
            "registered_version": None,
        }

    logger.info(
        "Candidate accepted. Registering model ID %s.",
        training_result["model_id"],
    )

    registration_result = register_validate_promote_clustering.submit(
        training_result["model_id"],
        customers,
    ).result()

    result = {
        "status": "promoted",
        "run_id": training_result["run_id"],
        "model_id": training_result["model_id"],
        "acceptance": acceptance,
        "registration": registration_result,
    }

    logger.info("MLOps lifecycle completed: %s", result)

    return result


if __name__ == "__main__":
    customer_clustering_mlops_flow()
