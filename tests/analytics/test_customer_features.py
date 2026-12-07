from pathlib import Path

from pipelines.analytics.customer_features import CustomerFeatures
from pipelines.warehouse.database_config import Database


def test_customer_features_should_include_only_customers_with_rfm(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "warehouse" / "test.duckdb"

    database = Database(database_path)

    database.execute(
        """
        CREATE SCHEMA analytics;

        CREATE TABLE analytics.customer_metrics (
            customer_unique_id VARCHAR,
            total_orders BIGINT,
            total_items BIGINT,
            total_spent DOUBLE,
            average_order_value DOUBLE,
            first_order_date TIMESTAMP,
            last_order_date TIMESTAMP,
            customer_lifetime_days BIGINT
        );

        CREATE TABLE analytics.customer_rfm (
            customer_unique_id VARCHAR,
            recency BIGINT,
            frequency BIGINT,
            monetary DOUBLE,
            recency_score BIGINT,
            frequency_score BIGINT,
            monetary_score BIGINT,
            rfm_score BIGINT,
            segment VARCHAR
        );

        INSERT INTO analytics.customer_metrics VALUES
            (
                'unique-1',
                2,
                5,
                300.00,
                150.00,
                '2026-01-01',
                '2026-01-11',
                10
            ),
            (
                'unique-2',
                0,
                0,
                0.00,
                0.00,
                NULL,
                NULL,
                NULL
            );

        INSERT INTO analytics.customer_rfm VALUES
            (
                'unique-1',
                10,
                2,
                300.00,
                4,
                3,
                5,
                12,
                'Loyal Customers'
            );
        """
    )

    features = CustomerFeatures(database)
    features.build()

    result = database.query(
        """
        SELECT
            customer_unique_id,
            total_orders,
            total_spent,
            recency,
            frequency,
            monetary,
            rfm_score,
            segment
        FROM analytics.customer_features
        ORDER BY customer_unique_id
        """
    )

    assert result == [
        (
            "unique-1",
            2,
            300.00,
            10,
            2,
            300.00,
            12,
            "Loyal Customers",
        )
    ]
