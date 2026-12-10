from typing import Any

import pandas as pd
import pytest

import pipelines.orchestration.customer_clustering_batch_flow as batch_flow


def test_batch_flow_should_load_customers_and_execute_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a", "customer_b"],
            "recency": [15, 180],
            "frequency": [1, 3],
            "monetary": [80.0, 450.0],
        }
    )

    expected_result: dict[str, Any] = {
        "status": "success",
        "model_name": "customer-clustering-kmeans",
        "model_alias": "candidate",
        "model_version": "3",
        "model_run_id": "run-123",
        "model_uri": "models:/customer-clustering-kmeans/3",
        "source_table": "dbt_dev.customer_features",
        "customer_count": 2,
        "persisted_count": 2,
    }

    def load_mock() -> pd.DataFrame:
        return customers

    def inference_mock(
        loaded_customers: pd.DataFrame,
    ) -> dict[str, Any]:
        return expected_result

    monkeypatch.setattr(
        batch_flow,
        "load_batch_customers",
        load_mock,
    )
    monkeypatch.setattr(
        batch_flow,
        "execute_batch_inference",
        inference_mock,
    )

    result = batch_flow.customer_clustering_batch_flow()

    assert result == expected_result


def test_batch_flow_should_propagate_inference_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    customers = pd.DataFrame(
        {
            "customer_unique_id": ["customer_a"],
            "recency": [15],
            "frequency": [1],
            "monetary": [80.0],
        }
    )

    def raise_inference_error(
        loaded_customers: pd.DataFrame,
    ) -> dict[str, Any]:
        raise RuntimeError("Model Registry unavailable.")

    monkeypatch.setattr(
        batch_flow,
        "load_batch_customers",
        lambda: customers,
    )
    monkeypatch.setattr(
        batch_flow,
        "execute_batch_inference",
        raise_inference_error,
    )

    with pytest.raises(RuntimeError, match="Model Registry unavailable"):
        batch_flow.customer_clustering_batch_flow()
