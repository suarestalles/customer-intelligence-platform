import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

from pipelines.ml.customer_clustering import prepare_customer_features
from pipelines.ml.customer_clustering_pipeline import (
    build_customer_clustering_pipeline,
)


@pytest.fixture
def customers() -> pd.DataFrame:
    rng = np.random.default_rng(42)

    return pd.DataFrame(
        {
            "recency": rng.integers(0, 700, size=200),
            "frequency": rng.integers(1, 8, size=200),
            "monetary": rng.uniform(10, 1500, size=200),
        }
    )


def test_pipeline_should_reproduce_existing_clustering(customers):
    scaled_features, _ = prepare_customer_features(customers)

    reference_model = KMeans(
        n_clusters=4,
        random_state=42,
        n_init=20,
    )
    reference_labels = reference_model.fit_predict(scaled_features)

    pipeline = build_customer_clustering_pipeline(
        n_clusters=4,
        random_state=42,
        n_init=20,
    )
    pipeline_labels = pipeline.fit_predict(customers)

    agreement = adjusted_rand_score(reference_labels, pipeline_labels)

    assert agreement == pytest.approx(1.0)
    assert pipeline.named_steps["kmeans"].inertia_ == pytest.approx(reference_model.inertia_)


def test_pipeline_should_predict_after_training(customers):
    pipeline = build_customer_clustering_pipeline()
    pipeline.fit(customers)

    predictions = pipeline.predict(customers)

    assert len(predictions) == len(customers)
    assert set(predictions).issubset({0, 1, 2, 3})


def test_pipeline_should_reject_missing_features(customers):
    invalid_customers = customers.drop(columns=["monetary"])

    pipeline = build_customer_clustering_pipeline()

    with pytest.raises(ValueError, match="Missing required columns"):
        pipeline.fit(invalid_customers)


def test_pipeline_should_reject_negative_recency(customers):
    invalid_customers = customers.copy()
    invalid_customers.loc[0, "recency"] = -1

    pipeline = build_customer_clustering_pipeline()

    with pytest.raises(ValueError, match="Recency"):
        pipeline.fit(invalid_customers)


def test_pipeline_should_reject_negative_monetary(customers):
    invalid_customers = customers.copy()
    invalid_customers.loc[0, "monetary"] = -1

    pipeline = build_customer_clustering_pipeline()

    with pytest.raises(ValueError, match="Monetary"):
        pipeline.fit(invalid_customers)
