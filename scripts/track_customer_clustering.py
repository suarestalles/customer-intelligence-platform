"""Track and persist the customer clustering pipeline with MLflow."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow.models import infer_signature

from pipelines.ml.customer_clustering import (
    evaluate_kmeans,
    prepare_customer_features,
    profile_customer_clusters,
)
from pipelines.ml.customer_clustering_pipeline import (
    FEATURE_COLUMNS,
    build_customer_clustering_pipeline,
)
from pipelines.warehouse.database_config import Database

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"

TRACKING_URI = "sqlite:///mlflow.db"
EXPERIMENT_NAME = "customer-clustering"
RUN_NAME = "kmeans-k4-pipeline"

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


def main() -> None:
    """Train, evaluate, log, and reload the customer clustering pipeline."""
    customers = load_customer_features()
    model_input = customers.loc[:, FEATURE_COLUMNS].copy()

    scaled_features, _ = prepare_customer_features(model_input)

    evaluation = evaluate_kmeans(
        scaled_features,
        k_values=(N_CLUSTERS,),
        random_state=RANDOM_STATE,
        n_init=N_INIT,
        silhouette_sample_size=SILHOUETTE_SAMPLE_SIZE,
    )

    profiles = profile_customer_clusters(
        customers=customers,
        scaled_features=scaled_features,
        k_values=(N_CLUSTERS,),
        random_state=RANDOM_STATE,
        n_init=N_INIT,
    )

    metrics_row = evaluation.iloc[0]

    metrics = {
        "inertia": float(metrics_row["inertia"]),
        "silhouette": float(metrics_row["silhouette"]),
        "calinski_harabasz": float(metrics_row["calinski_harabasz"]),
        "davies_bouldin": float(metrics_row["davies_bouldin"]),
    }

    pipeline = build_customer_clustering_pipeline(
        n_clusters=N_CLUSTERS,
        random_state=RANDOM_STATE,
        n_init=N_INIT,
    )
    pipeline.fit(model_input)

    input_example = customers[["recency", "frequency", "monetary"]].head(5).astype("float64")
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

        mlflow.set_tags(
            {
                "project": "customer-intelligence-platform",
                "experiment_type": "customer-segmentation",
                "model_status": "experimental",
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

            metrics_path = artifact_directory / "evaluation_metrics.csv"
            profiles_path = artifact_directory / "cluster_profiles.csv"
            metadata_path = artifact_directory / "run_metadata.json"

            evaluation.to_csv(metrics_path, index=False)
            profiles.to_csv(profiles_path, index=False)

            metadata = {
                "experiment": EXPERIMENT_NAME,
                "source_table": "dbt_dev.customer_features",
                "customer_count": len(customers),
                "feature_columns": FEATURE_COLUMNS,
                "log_transform_columns": ["frequency", "monetary"],
                "scaler": "StandardScaler",
                "algorithm": "KMeans",
                "cluster_count": N_CLUSTERS,
                "model_uri": model_info.model_uri,
                "model_id": model_info.model_id,
                "reload_predictions_match": bool(predictions_match),
            }

            with metadata_path.open("w", encoding="utf-8") as file:
                json.dump(metadata, file, indent=4)

            mlflow.log_artifact(str(metrics_path), artifact_path="evaluation")
            mlflow.log_artifact(str(profiles_path), artifact_path="evaluation")
            mlflow.log_artifact(str(metadata_path), artifact_path="metadata")

        print("\nMLflow experiment completed.")
        print(f"Experiment: {EXPERIMENT_NAME}")
        print(f"Run ID: {run.info.run_id}")
        print(f"Model ID: {model_info.model_id}")
        print(f"Model URI: {model_info.model_uri}")
        print(f"Tracking URI: {TRACKING_URI}")
        print(f"Customers: {len(customers):,}")
        print(f"Reload predictions match: {predictions_match}")

        print("\nEvaluation metrics:")
        print(evaluation.round(4).to_string(index=False))

        print("\nCluster profiles:")
        print(profiles.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
