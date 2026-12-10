"""Reusable end-to-end pipeline for customer clustering."""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

FEATURE_COLUMNS = ["recency", "frequency", "monetary"]
LOG_COLUMNS = ["frequency", "monetary"]


def validate_and_transform_features(customers: pd.DataFrame) -> pd.DataFrame:
    """Validate customer features and apply log1p transformations."""
    missing_columns = set(FEATURE_COLUMNS) - set(customers.columns)

    if missing_columns:
        raise ValueError(f"Missing required columns: {sorted(missing_columns)}")

    features = customers.loc[:, FEATURE_COLUMNS].copy()

    try:
        features = features.astype("float64")
    except (TypeError, ValueError) as exc:
        raise ValueError("Customer features must be numeric.") from exc

    values = features.to_numpy()

    if not np.isfinite(values).all():
        raise ValueError("Customer features contain null or non-finite values.")

    if (features["recency"] < 0).any():
        raise ValueError("Recency cannot contain negative values.")

    if (features["frequency"] < 1).any():
        raise ValueError("Frequency must be at least 1.")

    if (features["monetary"] < 0).any():
        raise ValueError("Monetary cannot contain negative values.")

    features.loc[:, LOG_COLUMNS] = np.log1p(features[LOG_COLUMNS])

    return features


def build_customer_clustering_pipeline(
    n_clusters: int = 4,
    random_state: int = 42,
    n_init: int = 20,
) -> Pipeline:
    """Build the complete preprocessing and K-Means pipeline."""
    if n_clusters < 2:
        raise ValueError("n_clusters must be at least 2.")

    if n_init < 1:
        raise ValueError("n_init must be at least 1.")

    return Pipeline(
        steps=[
            (
                "feature_transform",
                FunctionTransformer(
                    validate_and_transform_features,
                    validate=False,
                ),
            ),
            ("scaler", StandardScaler()),
            (
                "kmeans",
                KMeans(
                    n_clusters=n_clusters,
                    random_state=random_state,
                    n_init=n_init,
                ),
            ),
        ]
    )
