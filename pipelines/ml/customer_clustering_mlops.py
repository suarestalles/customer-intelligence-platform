"""MLflow lifecycle operations for customer clustering."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow import MlflowClient
from mlflow.models import infer_signature

from pipelines.ml.customer_clustering import (
    evaluate_clustering_stability,
    evaluate_kmeans,
    evaluate_sample_stability,
    prepare_customer_features,
    profile_customer_clusters,
)
from pipelines.ml.customer_clustering_pipeline import (
    FEATURE_COLUMNS,
    build_customer_clustering_pipeline,
)
from pipelines.ml.customer_clustering_validation import (
    evaluate_clustering_candidate,
)
from pipelines.warehouse.database_config import Database

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"

TRACKING_URI = "sqlite:///mlflow.db"
EXPERIMENT_NAME = "customer-clustering"
RUN_NAME = "kmeans-k4-pipeline"

MODEL_NAME = "customer-clustering-kmeans"

N_CLUSTERS = 4
RANDOM_STATE = 42
N_INIT = 20
SILHOUETTE_SAMPLE_SIZE = 10_000


def load_customer_features() -> pd.DataFrame:
    """Load customer behavioral features from the dbt warehouse model."""
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"DuckDB warehouse not found: {DATABASE_PATH}")

    database = Database(DATABASE_PATH)

    rows = database.query(
        """
        SELECT
            customer_unique_id,
            recency,
            frequency,
            monetary,
            segment
        FROM dbt_dev.customer_features
        ORDER BY customer_unique_id
        """
    )

    columns = [
        "customer_unique_id",
        "recency",
        "frequency",
        "monetary",
        "segment",
    ]

    customers = pd.DataFrame(rows, columns=columns)

    if customers.empty:
        raise ValueError("No customer records found in dbt_dev.customer_features.")

    return customers


def train_and_track_customer_clustering(
    customers: pd.DataFrame,
) -> dict[str, Any]:
    """Train, evaluate, validate, and track a K-Means candidate."""
    model_input = customers.loc[:, FEATURE_COLUMNS].copy()

    scaled_features, _ = prepare_customer_features(model_input)
    scaled_array = np.asarray(scaled_features)

    evaluation = evaluate_kmeans(
        scaled_array,
        k_values=(N_CLUSTERS,),
        random_state=RANDOM_STATE,
        n_init=N_INIT,
        silhouette_sample_size=SILHOUETTE_SAMPLE_SIZE,
    )

    profiles = profile_customer_clusters(
        customers=customers,
        scaled_features=scaled_array,
        k_values=(N_CLUSTERS,),
        random_state=RANDOM_STATE,
        n_init=N_INIT,
    )

    initialization_stability = evaluate_clustering_stability(
        scaled_array,
        k_values=(N_CLUSTERS,),
        n_init=N_INIT,
    )

    sample_stability = evaluate_sample_stability(
        model_input,
        k_values=(N_CLUSTERS,),
        n_init=N_INIT,
    )

    metrics_row = evaluation.iloc[0]
    initialization_row = initialization_stability.iloc[0]
    sample_row = sample_stability.iloc[0]

    metrics = {
        "inertia": float(metrics_row["inertia"]),
        "silhouette": float(metrics_row["silhouette"]),
        "calinski_harabasz": float(metrics_row["calinski_harabasz"]),
        "davies_bouldin": float(metrics_row["davies_bouldin"]),
        "initialization_stability_ari": float(initialization_row["ari_mean"]),
        "sample_stability_ari": float(sample_row["ari_mean"]),
    }

    cluster_sizes = [int(size) for size in profiles["customer_count"].tolist()]

    acceptance = evaluate_clustering_candidate(
        silhouette=metrics["silhouette"],
        davies_bouldin=metrics["davies_bouldin"],
        cluster_sizes=cluster_sizes,
        initialization_stability_ari=metrics["initialization_stability_ari"],
        sample_stability_ari=metrics["sample_stability_ari"],
    )

    pipeline = build_customer_clustering_pipeline(
        n_clusters=N_CLUSTERS,
        random_state=RANDOM_STATE,
        n_init=N_INIT,
    )
    pipeline.fit(model_input)

    input_example = model_input.head(5).astype("float64")
    example_predictions = pipeline.predict(input_example)
    signature = infer_signature(input_example, example_predictions)

    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    with mlflow.start_run(run_name=RUN_NAME) as run:
        mlflow.log_params(
            {
                "algorithm": "KMeans",
                "n_clusters": N_CLUSTERS,
                "random_state": RANDOM_STATE,
                "n_init": N_INIT,
                "features": ",".join(FEATURE_COLUMNS),
                "log_transform": "frequency,monetary",
                "scaler": "StandardScaler",
                "silhouette_sample_size": SILHOUETTE_SAMPLE_SIZE,
                "dataset": "dbt_dev.customer_features",
                "dataset_rows": len(customers),
            }
        )

        mlflow.log_metrics(metrics)
        accepted = acceptance["accepted"]

        if not isinstance(accepted, bool):
            raise TypeError("Acceptance result must be a boolean.")

        mlflow.log_metric("candidate_accepted", float(accepted))

        checks = acceptance["checks"]

        if not isinstance(checks, dict):
            raise TypeError("Acceptance checks must be a dictionary.")

        for check_name, passed in checks.items():
            mlflow.log_metric(
                f"validation_{check_name}",
                float(bool(passed)),
            )

        mlflow.set_tags(
            {
                "project": "customer-intelligence-platform",
                "experiment_type": "customer-segmentation",
                "model_status": ("accepted" if acceptance["accepted"] else "rejected"),
                "selection_reason": "stable-and-interpretable-k4",
            }
        )

        model_info = mlflow.sklearn.log_model(
            sk_model=pipeline,
            name="customer-clustering-k4",
            signature=signature,
            input_example=input_example,
            skops_trusted_types=[
                "pipelines.ml.customer_clustering_pipeline.validate_and_transform_features"
            ],
        )

        loaded_model = mlflow.sklearn.load_model(model_info.model_uri)

        original_predictions = pipeline.predict(model_input)
        loaded_predictions = loaded_model.predict(model_input)

        predictions_match = np.array_equal(
            original_predictions,
            loaded_predictions,
        )

        if not predictions_match:
            raise RuntimeError(
                "Predictions from the loaded model differ from the original pipeline."
            )

        mlflow.log_metric("reload_prediction_match", 1.0)

        with TemporaryDirectory() as temporary_directory:
            artifact_directory = Path(temporary_directory)

            evaluation.to_csv(
                artifact_directory / "evaluation_metrics.csv",
                index=False,
            )
            profiles.to_csv(
                artifact_directory / "cluster_profiles.csv",
                index=False,
            )
            initialization_stability.to_csv(
                artifact_directory / "initialization_stability.csv",
                index=False,
            )
            sample_stability.to_csv(
                artifact_directory / "sample_stability.csv",
                index=False,
            )

            metadata = {
                "experiment": EXPERIMENT_NAME,
                "source_table": "dbt_dev.customer_features",
                "customer_count": len(customers),
                "feature_columns": FEATURE_COLUMNS,
                "algorithm": "KMeans",
                "cluster_count": N_CLUSTERS,
                "model_id": model_info.model_id,
                "model_uri": model_info.model_uri,
                "reload_predictions_match": bool(predictions_match),
                "acceptance": acceptance,
            }

            metadata_path = artifact_directory / "run_metadata.json"
            metadata_path.write_text(
                json.dumps(metadata, indent=4),
                encoding="utf-8",
            )

            for filename in (
                "evaluation_metrics.csv",
                "cluster_profiles.csv",
                "initialization_stability.csv",
                "sample_stability.csv",
            ):
                mlflow.log_artifact(
                    str(artifact_directory / filename),
                    artifact_path="evaluation",
                )

            mlflow.log_artifact(
                str(metadata_path),
                artifact_path="metadata",
            )

        result = {
            "run_id": run.info.run_id,
            "model_id": model_info.model_id,
            "model_uri": model_info.model_uri,
            "metrics": metrics,
            "acceptance": acceptance,
            "predictions_match": predictions_match,
        }

    return result


def register_validate_and_promote_candidate(
    model_id: str,
    customers: pd.DataFrame,
) -> dict[str, Any]:
    """Register a validated candidate and update the candidate alias."""
    mlflow.set_tracking_uri(TRACKING_URI)
    client = MlflowClient(tracking_uri=TRACKING_URI)

    model_uri = f"models:/{model_id}"

    registered_version = mlflow.register_model(
        model_uri=model_uri,
        name=MODEL_NAME,
    )

    version = registered_version.version
    version_uri = f"models:/{MODEL_NAME}/{version}"

    client.update_registered_model(
        name=MODEL_NAME,
        description=(
            "K-Means customer segmentation using recency, frequency, "
            "and monetary features. Four clusters with log1p transformations "
            "and StandardScaler."
        ),
    )

    registered_model = mlflow.sklearn.load_model(version_uri)
    original_model = mlflow.sklearn.load_model(model_uri)

    features = customers.loc[:, FEATURE_COLUMNS].astype("float64")

    registered_predictions = registered_model.predict(features)
    original_predictions = original_model.predict(features)

    predictions_match = np.array_equal(
        registered_predictions,
        original_predictions,
    )

    if not predictions_match:
        client.set_model_version_tag(
            name=MODEL_NAME,
            version=version,
            key="validation_status",
            value="failed",
        )
        raise AssertionError(
            "Registered model predictions differ from the logged model. "
            "The candidate alias was not changed."
        )

    if not set(registered_predictions).issubset(set(range(N_CLUSTERS))):
        client.set_model_version_tag(
            name=MODEL_NAME,
            version=version,
            key="validation_status",
            value="failed",
        )
        raise AssertionError(
            "Registered model returned unexpected cluster labels. "
            "The candidate alias was not changed."
        )

    client.set_model_version_tag(
        name=MODEL_NAME,
        version=version,
        key="validation_status",
        value="passed",
    )

    # Update the alias only after the registered version passes inference checks.
    client.set_registered_model_alias(
        name=MODEL_NAME,
        alias="candidate",
        version=version,
    )

    return {
        "model_name": MODEL_NAME,
        "version": version,
        "model_uri": f"models:/{MODEL_NAME}@candidate",
        "predictions_match": predictions_match,
    }
