from pathlib import Path

import pytest

from app.repositories.analytics_repo import AnalyticsRepository
from pipelines.warehouse.database_config import Database


@pytest.fixture
def repository(tmp_path: Path) -> AnalyticsRepository:
    database = Database(tmp_path / "test_clusters.duckdb")

    database.execute("CREATE SCHEMA analytics")

    database.execute(
        """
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
        )
        """
    )

    database.execute(
        """
        CREATE TABLE analytics.customer_metrics (
            customer_unique_id VARCHAR,
            total_orders INTEGER,
            total_spent DOUBLE
        )
        """
    )

    database.execute(
        """
        CREATE TABLE analytics.customer_rfm (
            customer_unique_id VARCHAR,
            recency INTEGER,
            frequency INTEGER,
            monetary DOUBLE,
            segment VARCHAR
        )
        """
    )

    database.execute(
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
                'customer-3', 0, 'customer-clustering-kmeans',
                '2', 'candidate', 'run-123',
                TIMESTAMP '2026-12-10 10:00:00',
                'batch-123', 'dbt_dev.customer_features'
            ),
            (
                'customer-4', 1, 'customer-clustering-kmeans',
                '2', 'candidate', 'run-123',
                TIMESTAMP '2026-12-10 10:00:00',
                'batch-123', 'dbt_dev.customer_features'
            )
        """
    )

    database.execute(
        """
        INSERT INTO analytics.customer_metrics VALUES
            ('customer-1', 2, 500.00),
            ('customer-2', 1, 300.00),
            ('customer-3', 3, 200.00),
            ('customer-4', 1, 100.00)
        """
    )

    database.execute(
        """
        INSERT INTO analytics.customer_rfm VALUES
            ('customer-1', 30, 2, 500.00, 'At Risk High Value'),
            ('customer-2', 60, 1, 300.00, 'At Risk High Value'),
            ('customer-3', 90, 3, 200.00, 'Low Value Inactive'),
            ('customer-4', 120, 2, 100.00, 'Loyal High Value')
        """
    )

    return AnalyticsRepository(database)


def test_get_cluster_distribution_returns_counts_and_percentages(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_cluster_distribution()

    assert len(result) == 2

    assert result[0][0] == 0
    assert result[0][1] == 3
    assert float(result[0][2]) == pytest.approx(75.0)

    assert result[1][0] == 1
    assert result[1][1] == 1
    assert float(result[1][2]) == pytest.approx(25.0)


def test_get_cluster_model_metadata_returns_current_batch(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_cluster_model_metadata()

    assert result is not None
    assert result[0] == "customer-clustering-kmeans"
    assert result[1] == "2"
    assert result[2] == "candidate"
    assert result[3] == "run-123"
    assert result[4].year == 2026
    assert result[4].month == 12
    assert result[5] == "batch-123"
    assert result[6] == "dbt_dev.customer_features"


def test_get_customer_cluster_returns_customer_assignment(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_customer_cluster("customer-1")

    assert result is not None
    assert result[0] == "customer-1"
    assert result[1] == 0
    assert result[2] == "2"
    assert result[3] == "candidate"


def test_get_customer_cluster_returns_none_for_unknown_customer(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_customer_cluster("unknown-customer")

    assert result is None


def test_get_cluster_customers_returns_only_requested_cluster(
    repository: AnalyticsRepository,
) -> None:
    total_customers, customers = repository.get_cluster_customers(
        cluster_id=0,
    )

    assert total_customers == 3
    assert len(customers) == 3
    assert all(customer[1] == 0 for customer in customers)


def test_get_cluster_customers_orders_by_total_spent(
    repository: AnalyticsRepository,
) -> None:
    _, customers = repository.get_cluster_customers(cluster_id=0)

    customer_ids = [customer[0] for customer in customers]

    assert customer_ids == [
        "customer-1",
        "customer-2",
        "customer-3",
    ]


def test_get_cluster_customers_supports_pagination(
    repository: AnalyticsRepository,
) -> None:
    total_customers, customers = repository.get_cluster_customers(
        cluster_id=0,
        limit=1,
        offset=1,
    )

    assert total_customers == 3
    assert len(customers) == 1
    assert customers[0][0] == "customer-2"


def test_get_cluster_customers_returns_empty_list_for_empty_cluster(
    repository: AnalyticsRepository,
) -> None:
    total_customers, customers = repository.get_cluster_customers(
        cluster_id=99,
    )

    assert total_customers == 0
    assert customers == []


def test_get_cluster_model_metadata_raises_when_multiple_batches_exist(
    repository: AnalyticsRepository,
) -> None:
    database = repository.database

    database.execute(
        """
        INSERT INTO analytics.customer_clusters VALUES (
            'customer-5', 1, 'customer-clustering-kmeans',
            '3', 'candidate', 'run-456',
            TIMESTAMP '2026-12-10 11:00:00',
            'batch-456', 'dbt_dev.customer_features'
        )
        """
    )

    with pytest.raises(
        RuntimeError,
        match="Multiple batch metadata records",
    ):
        repository.get_cluster_model_metadata()


def test_get_rfm_cluster_profiles_returns_customer_profiles(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_rfm_cluster_profiles()

    assert len(result) == 3

    profiles = {(row[0], row[1]): row for row in result}

    at_risk = profiles[("At Risk High Value", 0)]

    assert at_risk[2] == 2
    assert float(at_risk[3]) == pytest.approx(100.0)
    assert float(at_risk[4]) == pytest.approx(200 / 3)
    assert float(at_risk[5]) == pytest.approx(45.0)
    assert float(at_risk[6]) == pytest.approx(45.0)
    assert float(at_risk[7]) == pytest.approx(1.5)
    assert float(at_risk[8]) == pytest.approx(400.0)
    assert float(at_risk[9]) == pytest.approx(400.0)
    assert float(at_risk[10]) == pytest.approx(800.0)
    assert float(at_risk[11]) == pytest.approx(800 / 1100 * 100)
    assert float(at_risk[12]) == pytest.approx(50.0)


def test_get_rfm_cluster_profiles_percentages_are_consistent(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_rfm_cluster_profiles()

    segment_percentages: dict[str, float] = {}
    cluster_percentages: dict[int, float] = {}
    total_revenue_share = 0.0

    for row in result:
        segment = str(row[0])
        cluster_id = int(row[1])

        segment_percentages[segment] = segment_percentages.get(segment, 0.0) + float(row[3])

        cluster_percentages[cluster_id] = cluster_percentages.get(cluster_id, 0.0) + float(row[4])

        total_revenue_share += float(row[11])

    for percentage in segment_percentages.values():
        assert percentage == pytest.approx(100.0)

    for percentage in cluster_percentages.values():
        assert percentage == pytest.approx(100.0)

    assert total_revenue_share == pytest.approx(100.0)


def test_get_rfm_cluster_profiles_identifies_repeat_customers(
    repository: AnalyticsRepository,
) -> None:
    result = repository.get_rfm_cluster_profiles()

    profiles = {(row[0], row[1]): row for row in result}

    loyal_high_value = profiles[("Loyal High Value", 1)]

    assert loyal_high_value[2] == 1
    assert float(loyal_high_value[12]) == pytest.approx(100.0)
