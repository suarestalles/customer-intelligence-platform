"""Register the selected customer clustering model in MLflow."""

import mlflow
from mlflow import MlflowClient

TRACKING_URI = "sqlite:///mlflow.db"

MODEL_NAME = "customer-clustering-kmeans"
MODEL_ID = "m-8681e60ded7441dc960259dac0ab9eb3"
MODEL_URI = f"models:/{MODEL_ID}"


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)

    client = MlflowClient(tracking_uri=TRACKING_URI)

    # Register the logged model as Version 1.
    registered_version = mlflow.register_model(
        model_uri=MODEL_URI,
        name=MODEL_NAME,
    )

    client.update_registered_model(
        name=MODEL_NAME,
        description=(
            "K-Means customer segmentation model using recency, "
            "frequency and monetary features. Four clusters, "
            "with log1p transformations and StandardScaler."
        ),
    )

    client.set_model_version_tag(
        name=MODEL_NAME,
        version=registered_version.version,
        key="validation_status",
        value="pending",
    )

    client.set_registered_model_alias(
        name=MODEL_NAME,
        alias="candidate",
        version=registered_version.version,
    )

    print("\nModel registered successfully.")
    print(f"Name: {MODEL_NAME}")
    print(f"Version: {registered_version.version}")
    print(f"Status: {registered_version.status}")
    print("Alias: candidate")
    print(f"URI: models:/{MODEL_NAME}@candidate")


if __name__ == "__main__":
    main()
