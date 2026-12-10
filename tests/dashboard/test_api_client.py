from typing import Any
from unittest.mock import Mock, patch

import pytest

from dashboard.api_client import AnalyticsAPIClient


@pytest.fixture
def client() -> AnalyticsAPIClient:
    return AnalyticsAPIClient("http://localhost:8000/")


def mock_response(payload: Any) -> Mock:
    response = Mock()
    response.json.return_value = payload
    return response


def test_get_clusters_should_return_distribution_and_metadata(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "total_customers": 3,
        "clusters": [
            {
                "cluster_id": 0,
                "customer_count": 2,
                "percentage": 66.67,
            },
            {
                "cluster_id": 1,
                "customer_count": 1,
                "percentage": 33.33,
            },
        ],
        "model": {
            "model_name": "customer-clustering-kmeans",
            "model_version": "2",
            "model_alias": "candidate",
            "model_run_id": "run-123",
            "inference_timestamp": "2026-12-10T10:00:00",
            "batch_id": "batch-123",
            "source_table": "dbt_dev.customer_features",
        },
    }

    mock_get = Mock(return_value=mock_response(payload))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    result = client.get_clusters()

    assert result == payload
    mock_get.assert_called_once_with(
        "http://localhost:8000/api/v1/analytics/clusters",
        timeout=10.0,
    )


def test_get_customer_cluster_should_encode_customer_id(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "customer_id": "customer/123",
        "cluster_id": 1,
        "model_version": "2",
        "model_alias": "candidate",
        "inference_timestamp": "2026-12-10T10:00:00",
    }

    mock_get = Mock(return_value=mock_response(payload))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    result = client.get_customer_cluster("customer/123")

    assert result == payload
    mock_get.assert_called_once_with(
        "http://localhost:8000/api/v1/analytics/customer/customer%2F123/cluster",
        timeout=10.0,
    )


def test_get_cluster_customers_should_send_pagination_parameters(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "cluster_id": 1,
        "total_customers": 100,
        "customers": [
            {
                "customer_id": "customer-1",
                "cluster_id": 1,
                "total_orders": 3,
                "total_spent": 450.0,
                "recency": 30,
                "frequency": 3,
                "monetary": 450.0,
            }
        ],
    }

    mock_get = Mock(return_value=mock_response(payload))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    result = client.get_cluster_customers(
        cluster_id=1,
        limit=10,
        offset=20,
    )

    assert result == payload
    mock_get.assert_called_once_with(
        "http://localhost:8000/api/v1/analytics/clusters/1/customers?limit=10&offset=20",
        timeout=10.0,
    )


def test_get_cluster_customers_should_use_default_pagination(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "cluster_id": 0,
        "total_customers": 0,
        "customers": [],
    }

    mock_get = Mock(return_value=mock_response(payload))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    result = client.get_cluster_customers(cluster_id=0)

    assert result == payload
    mock_get.assert_called_once_with(
        "http://localhost:8000/api/v1/analytics/clusters/0/customers?limit=20&offset=0",
        timeout=10.0,
    )


def test_get_clusters_should_reject_non_object_response(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_get = Mock(return_value=mock_response([]))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    with pytest.raises(ValueError, match="Expected a JSON object"):
        client.get_clusters()


def test_get_segments_should_reject_non_list_response(
    client: AnalyticsAPIClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_get = Mock(return_value=mock_response({"segments": []}))
    monkeypatch.setattr("dashboard.api_client.httpx2.get", mock_get)

    with pytest.raises(ValueError, match="Expected a JSON list"):
        client.get_segments()


def test_get_rfm_cluster_comparison_returns_cells() -> None:
    payload = {
        "total_customers": 93358,
        "cells": [
            {
                "rfm_segment": "Champions",
                "cluster_id": 1,
                "customer_count": 32,
                "segment_percentage": 100.0,
                "cluster_percentage": 1.14,
            },
            {
                "rfm_segment": "High Value One-Time",
                "cluster_id": 0,
                "customer_count": 100,
                "segment_percentage": 50.0,
                "cluster_percentage": 0.36,
            },
        ],
    }

    client = AnalyticsAPIClient(base_url="http://testserver")

    with patch.object(client, "_get_dict", return_value=payload) as mock_get:
        result = client.get_rfm_cluster_comparison()

    mock_get.assert_called_once_with("/api/v1/analytics/segmentation/comparison")
    assert result == payload
