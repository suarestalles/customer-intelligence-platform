"""Tests for the customer clustering MLOps registry lifecycle."""

from unittest.mock import Mock

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
import pytest

import pipelines.ml.customer_clustering_mlops as mlops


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
def registered_model() -> Mock:
    model = Mock()
    model.version = "3"
    return model


@pytest.fixture
def mlflow_client(monkeypatch: pytest.MonkeyPatch) -> Mock:
    client = Mock()

    monkeypatch.setattr(mlops, "MlflowClient", Mock(return_value=client))
    monkeypatch.setattr(mlflow, "set_tracking_uri", Mock())

    return client


def configure_model_loading(
    monkeypatch: pytest.MonkeyPatch,
    predictions: np.ndarray,
) -> None:
    registered_model = Mock()
    original_model = Mock()

    registered_model.predict.return_value = predictions
    original_model.predict.return_value = predictions.copy()

    monkeypatch.setattr(
        mlflow.sklearn,
        "load_model",
        Mock(side_effect=[registered_model, original_model]),
    )


def test_valid_model_is_promoted(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    registered_model: Mock,
    mlflow_client: Mock,
) -> None:
    predictions = np.array([0, 1, 3])

    monkeypatch.setattr(
        mlflow,
        "register_model",
        Mock(return_value=registered_model),
    )
    configure_model_loading(monkeypatch, predictions)

    result = mlops.register_validate_and_promote_candidate(
        model_id="test-model-id",
        customers=customers,
    )

    assert result["predictions_match"] is True
    assert result["version"] == "3"

    mlflow_client.set_model_version_tag.assert_called_once_with(
        name=mlops.MODEL_NAME,
        version="3",
        key="validation_status",
        value="passed",
    )

    mlflow_client.set_registered_model_alias.assert_called_once_with(
        name=mlops.MODEL_NAME,
        alias="candidate",
        version="3",
    )


def test_prediction_mismatch_does_not_promote_model(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    registered_model: Mock,
    mlflow_client: Mock,
) -> None:
    registered_model_model = Mock()
    original_model = Mock()

    registered_model_model.predict.return_value = np.array([0, 1, 2])
    original_model.predict.return_value = np.array([0, 1, 3])

    monkeypatch.setattr(
        mlflow,
        "register_model",
        Mock(return_value=registered_model),
    )
    monkeypatch.setattr(
        mlflow.sklearn,
        "load_model",
        Mock(side_effect=[registered_model_model, original_model]),
    )

    with pytest.raises(AssertionError):
        mlops.register_validate_and_promote_candidate(
            model_id="test-model-id",
            customers=customers,
        )

    mlflow_client.set_model_version_tag.assert_called_once_with(
        name=mlops.MODEL_NAME,
        version="3",
        key="validation_status",
        value="failed",
    )

    mlflow_client.set_registered_model_alias.assert_not_called()


def test_inference_error_does_not_promote_model(
    monkeypatch: pytest.MonkeyPatch,
    customers: pd.DataFrame,
    registered_model: Mock,
    mlflow_client: Mock,
) -> None:
    registered_model_model = Mock()
    original_model = Mock()

    registered_model_model.predict.side_effect = RuntimeError("Inference failed")

    monkeypatch.setattr(
        mlflow,
        "register_model",
        Mock(return_value=registered_model),
    )
    monkeypatch.setattr(
        mlflow.sklearn,
        "load_model",
        Mock(side_effect=[registered_model_model, original_model]),
    )

    with pytest.raises(RuntimeError, match="Inference failed"):
        mlops.register_validate_and_promote_candidate(
            model_id="test-model-id",
            customers=customers,
        )

    mlflow_client.set_registered_model_alias.assert_not_called()
