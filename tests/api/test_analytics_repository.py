from pathlib import Path

import pytest

from app.repositories.analytics_repo import AnalyticsRepository
from pipelines.warehouse.database_config import Database


def create_customer_metrics_table(database: Database) -> None:
    database.create_schema("analytics")

    database.execute("""
        CREATE TABLE analytics.customer_metrics (
            customer_unique_id VARCHAR,
            total_orders INTEGER,
            total_spent DOUBLE
        )
    """)


def test_get_kpis_should_calculate_global_average_order_value(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test.duckdb")
    create_customer_metrics_table(database)

    database.execute("""
        INSERT INTO analytics.customer_metrics VALUES
            ('customer_a', 2, 200.0),
            ('customer_b', 1, 200.0),
            ('customer_c', 0, 0.0)
    """)

    repository = AnalyticsRepository(database)

    result = repository.get_kpis()

    assert result[0] == 3
    assert result[1] == 3
    assert result[2] == pytest.approx(400.0)
    assert result[3] == pytest.approx(400.0 / 3)


def test_get_kpis_should_return_zero_aov_without_orders(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_empty_orders.duckdb")
    create_customer_metrics_table(database)

    database.execute("""
        INSERT INTO analytics.customer_metrics VALUES
            ('customer_a', 0, 0.0),
            ('customer_b', 0, 0.0)
    """)

    repository = AnalyticsRepository(database)

    result = repository.get_kpis()

    assert result[0] == 2
    assert result[1] == 0
    assert result[2] == pytest.approx(0.0)
    assert result[3] == pytest.approx(0.0)


def test_get_product_categories_should_exclude_null_categories(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_categories.duckdb")

    database.create_schema("raw")

    database.execute("""
        CREATE TABLE raw.orders (
            order_id VARCHAR,
            order_status VARCHAR
        )
    """)

    database.execute("""
        CREATE TABLE raw.order_items (
            order_id VARCHAR,
            product_id VARCHAR,
            price DOUBLE,
            freight_value DOUBLE
        )
    """)

    database.execute("""
        CREATE TABLE raw.products (
            product_id VARCHAR,
            product_category_name VARCHAR
        )
    """)

    database.execute("""
        INSERT INTO raw.orders VALUES
            ('order_1', 'delivered'),
            ('order_2', 'delivered'),
            ('order_3', 'canceled')
    """)

    database.execute("""
        INSERT INTO raw.order_items VALUES
            ('order_1', 'product_1', 100.0, 10.0),
            ('order_1', 'product_1', 50.0, 5.0),
            ('order_2', 'product_2', 80.0, 8.0),
            ('order_3', 'product_3', 200.0, 20.0)
    """)

    database.execute("""
        INSERT INTO raw.products VALUES
            ('product_1', 'beleza_saude'),
            ('product_2', NULL),
            ('product_3', 'livros')
    """)

    repository = AnalyticsRepository(database)

    summary, categories = repository.get_product_categories()

    assert summary[0] == 1
    assert len(categories) == 1

    category = categories[0]

    assert category[0] == "beleza_saude"
    assert category[1] == 2
    assert category[2] == 1
    assert category[3] == pytest.approx(150.0)
    assert category[4] == pytest.approx(15.0)


def test_get_customer_summary_should_include_customers_without_orders(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_customer_summary.duckdb")
    create_customer_metrics_table(database)

    database.execute("""
        INSERT INTO analytics.customer_metrics VALUES
            ('customer_a', 2, 200.0),
            ('customer_b', 1, 100.0),
            ('customer_c', 0, 0.0)
    """)

    repository = AnalyticsRepository(database)

    result = repository.get_customer_summary()

    assert result[0] == 3
    assert result[1] == pytest.approx(300.0)
    assert result[2] == pytest.approx(100.0)
    assert result[3] == pytest.approx(1.0)
