"""Tests for the customer clustering MLOps flow."""

from unittest.mock import Mock

import pandas as pd
import pytest

from pipelines.orchestration import mlops_flow


@pytest.fixture
def customers() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "recency": [15.0, 180.0, 450.0],
            "frequency": [1.0, 3.0, 1.0],
            "monetary": [80.0, 450.0, 120.0],
        }
    )


@pytest.fixture
def accepted_training_result() -> dict[str, object]:
    return {
        "run_id": "test-run-id",
        "model_id": "test-model-id",
        "acceptance": {
            "accepted": True,
            "checks": {
                "silhouette": True,
                "davies_bouldin": True,
                "minimum_cluster_size": True,
                "initialization_stability": True,
                "sample_stability": True,
            },
            "customer_count": 3,
        },
    }


def test_accepted_candidate_is_registered_and_promoted(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    accepted_training_result: dict[str, object],
) -> None:
    monkeypatch.setattr(
        mlops_flow,
        "load_customer_features",
        Mock(return_value=customers),
    )
    monkeypatch.setattr(
        mlops_flow,
        "train_and_track_customer_clustering",
        Mock(return_value=accepted_training_result),
    )

    registration_result = {
        "model_name": "customer-clustering-kmeans",
        "version": 2,
        "model_uri": "models:/customer-clustering-kmeans@candidate",
        "predictions_match": True,
    }

    register_mock = Mock(return_value=registration_result)

    monkeypatch.setattr(
        mlops_flow,
        "register_validate_and_promote_candidate",
        register_mock,
    )

    result = mlops_flow.customer_clustering_mlops_flow()

    assert result["status"] == "promoted"
    assert result["registration"] == registration_result

    register_mock.assert_called_once_with(
        model_id="test-model-id",
        customers=customers,
    )


def test_rejected_candidate_is_not_registered(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    accepted_training_result: dict[str, object],
) -> None:
    training_result = accepted_training_result.copy()
    training_result["acceptance"] = {
        "accepted": False,
        "checks": {
            "silhouette": False,
        },
        "customer_count": 3,
    }

    monkeypatch.setattr(
        mlops_flow,
        "load_customer_features",
        Mock(return_value=customers),
    )
    monkeypatch.setattr(
        mlops_flow,
        "train_and_track_customer_clustering",
        Mock(return_value=training_result),
    )

    register_mock = Mock()

    monkeypatch.setattr(
        mlops_flow,
        "register_validate_and_promote_candidate",
        register_mock,
    )

    result = mlops_flow.customer_clustering_mlops_flow()

    assert result["status"] == "rejected"
    assert result["registered_version"] is None
    register_mock.assert_not_called()


def test_training_failure_propagates(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
) -> None:
    monkeypatch.setattr(
        mlops_flow,
        "load_customer_features",
        Mock(return_value=customers),
    )

    monkeypatch.setattr(
        mlops_flow,
        "train_and_track_customer_clustering",
        Mock(side_effect=RuntimeError("Training failed")),
    )

    with pytest.raises(RuntimeError, match="Training failed"):
        mlops_flow.customer_clustering_mlops_flow()


def test_registration_failure_propagates(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    accepted_training_result: dict[str, object],
) -> None:
    monkeypatch.setattr(
        mlops_flow,
        "load_customer_features",
        Mock(return_value=customers),
    )
    monkeypatch.setattr(
        mlops_flow,
        "train_and_track_customer_clustering",
        Mock(return_value=accepted_training_result),
    )

    monkeypatch.setattr(
        mlops_flow,
        "register_validate_and_promote_candidate",
        Mock(side_effect=AssertionError("Inference validation failed")),
    )

    with pytest.raises(AssertionError, match="Inference validation failed"):
        mlops_flow.customer_clustering_mlops_flow()
