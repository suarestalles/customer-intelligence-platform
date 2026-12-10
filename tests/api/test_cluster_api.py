from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.routes.analytics_routes import get_analytics_service
from app.core.application import create_app
from app.repositories.analytics_repo import AnalyticsRepository
from app.services.analytics_service import AnalyticsService
from pipelines.warehouse.database_config import Database


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    database_path = tmp_path / "test_clusters.duckdb"
    database = Database(database_path)

    with database.connect() as connection:
        connection.execute(
            """
            CREATE SCHEMA analytics;

            CREATE TABLE analytics.customer_clusters (
                customer_unique_id VARCHAR,
                cluster_id INTEGER,
                model_name VARCHAR,
                model_version VARCHAR,
                model_alias VARCHAR,
                model_run_id VARCHAR,
                inference_timestamp TIMESTAMP,
                batch_id VARCHAR,
                source_table VARCHAR
            );

            CREATE TABLE analytics.customer_metrics (
                customer_unique_id VARCHAR,
                total_orders INTEGER,
                total_spent DOUBLE
            );

            CREATE TABLE analytics.customer_rfm (
                customer_unique_id VARCHAR,
                recency INTEGER,
                frequency INTEGER,
                monetary DOUBLE
            );
            """
        )

        connection.execute(
            """
            INSERT INTO analytics.customer_clusters VALUES
            (
                'customer-1', 0, 'customer-clustering-kmeans',
                '2', 'candidate', 'run-123',
                TIMESTAMP '2026-12-10 10:00:00',
                'batch-123', 'dbt_dev.customer_features'
            ),
            (
                'customer-2', 0, 'customer-clustering-kmeans',
                '2', 'candidate', 'run-123',
                TIMESTAMP '2026-12-10 10:00:00',
                'batch-123', 'dbt_dev.customer_features'
            ),
            (
                'customer-3', 1, 'customer-clustering-kmeans',
                '2', 'candidate', 'run-123',
                TIMESTAMP '2026-12-10 10:00:00',
                'batch-123', 'dbt_dev.customer_features'
            );
            """
        )

        connection.execute(
            """
            INSERT INTO analytics.customer_metrics VALUES
                ('customer-1', 2, 300.0),
                ('customer-2', 1, 100.0),
                ('customer-3', 3, 500.0);
            """
        )

        connection.execute(
            """
            INSERT INTO analytics.customer_rfm VALUES
                ('customer-1', 30, 2, 300.0),
                ('customer-2', 90, 1, 100.0),
                ('customer-3', 15, 3, 500.0);
            """
        )

    def override_service() -> AnalyticsService:
        repository = AnalyticsRepository(database)
        return AnalyticsService(repository)

    app = create_app()

    app.dependency_overrides[get_analytics_service] = override_service

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_get_clusters_should_return_distribution(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/analytics/clusters")

    assert response.status_code == 200

    data = response.json()

    assert data["total_customers"] == 3
    assert len(data["clusters"]) == 2
    assert data["model"]["model_version"] == "2"
    assert data["model"]["model_alias"] == "candidate"


def test_get_customer_cluster_should_return_cluster(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/analytics/customer/customer-1/cluster")

    assert response.status_code == 200

    data = response.json()

    assert data["customer_id"] == "customer-1"
    assert data["cluster_id"] == 0
    assert data["model_version"] == "2"


def test_get_customer_cluster_should_return_404_for_unknown_customer(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/analytics/customer/unknown/cluster")

    assert response.status_code == 404


def test_get_cluster_customers_should_return_customers(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/analytics/clusters/0/customers")

    assert response.status_code == 200

    data = response.json()

    assert data["cluster_id"] == 0
    assert data["total_customers"] == 2
    assert len(data["customers"]) == 2


def test_get_cluster_customers_should_support_pagination(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/v1/analytics/clusters/0/customers",
        params={"limit": 1, "offset": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_customers"] == 2
    assert len(data["customers"]) == 1


@pytest.mark.parametrize("limit", [0, 101, -1])
def test_get_cluster_customers_should_reject_invalid_limit(
    client: TestClient,
    limit: int,
) -> None:
    response = client.get(
        "/api/v1/analytics/clusters/0/customers",
        params={"limit": limit},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("offset", [-1, -10])
def test_get_cluster_customers_should_reject_invalid_offset(
    client: TestClient,
    offset: int,
) -> None:
    response = client.get(
        "/api/v1/analytics/clusters/0/customers",
        params={"offset": offset},
    )

    assert response.status_code == 422


def test_get_cluster_customers_should_reject_negative_cluster_id(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/analytics/clusters/-1/customers")

    assert response.status_code == 422
