"""Validate model loading and inference through the MLflow Registry."""

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from scripts.train_customer_clustering import load_customer_features

TRACKING_URI = "sqlite:///mlflow.db"
MODEL_NAME = "customer-clustering-kmeans"
MODEL_ALIAS = "candidate"

FEATURE_COLUMNS = ["recency", "frequency", "monetary"]


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)

    model_uri = f"models:/{MODEL_NAME}@{MODEL_ALIAS}"

    print(f"Loading registered model: {model_uri}")

    # Load through the Registry alias.
    registered_model = mlflow.sklearn.load_model(model_uri)

    # Load the original logged model for comparison.
    original_model_uri = "models:/m-8681e60ded7441dc960259dac0ab9eb3"
    original_model = mlflow.sklearn.load_model(original_model_uri)

    customers = load_customer_features()
    features = customers[FEATURE_COLUMNS].astype("float64")

    # Inference: predict only, without fitting or changing the model.
    registered_predictions = registered_model.predict(features)
    original_predictions = original_model.predict(features)

    predictions_match = np.array_equal(
        registered_predictions,
        original_predictions,
    )

    print("\nRegistered model validation:")
    print(f"Customers evaluated: {len(features):,}")
    print(f"Predictions match original model: {predictions_match}")

    if not predictions_match:
        raise AssertionError("Registered model predictions differ from original.")

    # Test genuinely new input records.
    new_customers = pd.DataFrame(
        {
            "recency": [15.0, 180.0, 450.0],
            "frequency": [1.0, 3.0, 1.0],
            "monetary": [80.0, 450.0, 120.0],
        }
    )

    new_predictions = registered_model.predict(new_customers)

    print("\nNew customer inference:")
    result = new_customers.copy()
    result["predicted_cluster"] = new_predictions

    print(result.to_string(index=False))

    if not set(new_predictions).issubset({0, 1, 2, 3}):
        raise AssertionError("Unexpected cluster labels.")

    print("\nRegistered model validation completed successfully.")


if __name__ == "__main__":
    main()
