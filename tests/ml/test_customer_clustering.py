import numpy as np
import pandas as pd
import pytest

from pipelines.ml.customer_clustering import (
    evaluate_kmeans,
    prepare_customer_features,
    profile_customer_clusters,
)


@pytest.fixture
def customers() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "recency": [10, 15, 20, 400, 420, 450],
            "frequency": [1, 1, 2, 1, 1, 3],
            "monetary": [50, 60, 100, 500, 600, 900],
        }
    )


def test_prepare_customer_features_returns_scaled_data(
    customers: pd.DataFrame,
) -> None:
    scaled, scaler = prepare_customer_features(customers)

    assert scaled.shape == (6, 3)
    assert np.isfinite(scaled).all()
    assert np.allclose(scaled.mean(axis=0), 0.0)
    assert scaler.n_features_in_ == 3


def test_prepare_customer_features_rejects_negative_monetary(
    customers: pd.DataFrame,
) -> None:
    customers.loc[0, "monetary"] = -10

    with pytest.raises(ValueError, match="Monetary value cannot be negative"):
        prepare_customer_features(customers)


def test_prepare_customer_features_rejects_null_values(
    customers: pd.DataFrame,
) -> None:
    customers.loc[0, "recency"] = np.nan

    with pytest.raises(ValueError, match="cannot contain null values"):
        prepare_customer_features(customers)


def test_evaluate_kmeans_returns_expected_metrics(
    customers: pd.DataFrame,
) -> None:
    scaled, _ = prepare_customer_features(customers)

    results = evaluate_kmeans(
        scaled,
        k_values=(2, 3),
        silhouette_sample_size=6,
    )

    assert len(results) == 2
    assert results["n_clusters"].tolist() == [2, 3]
    assert results["silhouette"].between(-1, 1).all()
    assert results["inertia"].ge(0).all()


def test_profile_customer_clusters_returns_expected_profiles(
    customers: pd.DataFrame,
) -> None:
    scaled, _ = prepare_customer_features(customers)

    profiles = profile_customer_clusters(
        customers=customers,
        scaled_features=scaled,
        k_values=(2,),
    )

    assert len(profiles) == 2
    assert profiles["customer_count"].sum() == len(customers)
    assert profiles["customer_pct"].sum() == pytest.approx(100.0)
    assert profiles["repeat_customers"].sum() == 2
    assert profiles["n_clusters"].eq(2).all()


def test_profile_customer_clusters_rejects_mismatched_lengths(
    customers: pd.DataFrame,
) -> None:
    scaled, _ = prepare_customer_features(customers)

    with pytest.raises(ValueError, match="same length"):
        profile_customer_clusters(
            customers=customers,
            scaled_features=scaled[:5],
            k_values=(2,),
        )


def test_evaluate_sample_stability_returns_expected_metrics(
    customers: pd.DataFrame,
) -> None:
    from pipelines.ml.customer_clustering import evaluate_sample_stability

    results = evaluate_sample_stability(
        customers=customers,
        k_values=(2,),
        random_states=(21, 42, 63),
        train_fraction=0.8,
        n_init=5,
    )

    assert len(results) == 1
    assert results.loc[0, "n_clusters"] == 2
    assert results.loc[0, "sample_size"] == 4
    assert results.loc[0, "comparisons"] == 3
    assert -1 <= results.loc[0, "ari_mean"] <= 1


def test_evaluate_sample_stability_rejects_invalid_fraction(
    customers: pd.DataFrame,
) -> None:
    from pipelines.ml.customer_clustering import evaluate_sample_stability

    with pytest.raises(ValueError, match="between zero and one"):
        evaluate_sample_stability(
            customers=customers,
            train_fraction=1.0,
        )
