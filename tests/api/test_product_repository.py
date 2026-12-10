from pathlib import Path
from unittest.mock import Mock

import pytest

from app.repositories.analytics_repo import AnalyticsRepository
from pipelines.warehouse.database_config import Database


def test_get_products_category_filter_keeps_delivered_status() -> None:
    database = Mock()
    database.query.side_effect = [
        [(10, 100, 5000.0)],
        [],
    ]

    repository = AnalyticsRepository(database)

    repository.get_products(
        category="beleza_saude",
        limit=20,
        offset=0,
    )

    assert database.query.call_count == 2

    summary_call = database.query.call_args_list[0]
    products_call = database.query.call_args_list[1]

    for call in (summary_call, products_call):
        query = call.args[0]

        assert "o.order_status = 'delivered'" in query
        assert "p.product_category_name = ?" in query

    assert summary_call.args[1] == ["beleza_saude"]
    assert products_call.args[1] == ["beleza_saude", 20, 0]


def test_get_products_without_category_keeps_delivered_status() -> None:
    database = Mock()
    database.query.side_effect = [
        [(10, 100, 5000.0)],
        [],
    ]

    repository = AnalyticsRepository(database)

    repository.get_products(limit=20, offset=0)

    summary_call = database.query.call_args_list[0]
    products_call = database.query.call_args_list[1]

    for call in (summary_call, products_call):
        query = call.args[0]

        assert "o.order_status = 'delivered'" in query

    assert summary_call.args[1] == []
    assert products_call.args[1] == [20, 0]


def test_get_products_should_keep_summary_consistent_with_paginated_results(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "test_products.duckdb")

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
            ('order_3', 'delivered'),
            ('order_4', 'canceled')
    """)

    database.execute("""
        INSERT INTO raw.order_items VALUES
            ('order_1', 'product_1', 100.0, 10.0),
            ('order_2', 'product_2', 75.0, 7.5),
            ('order_3', 'missing_product', 200.0, 20.0),
            ('order_4', 'product_3', 300.0, 30.0)
    """)

    database.execute("""
        INSERT INTO raw.products VALUES
            ('product_1', 'beleza_saude'),
            ('product_2', 'beleza_saude'),
            ('product_3', 'livros')
    """)

    repository = AnalyticsRepository(database)

    summary, first_page = repository.get_products(
        category="beleza_saude",
        limit=1,
        offset=0,
    )

    second_summary, second_page = repository.get_products(
        category="beleza_saude",
        limit=1,
        offset=1,
    )

    assert summary[0] == 2
    assert summary[1] == 2
    assert summary[2] == pytest.approx(175.0)

    assert second_summary == summary

    assert len(first_page) == 1
    assert len(second_page) == 1

    assert first_page[0][0] == "product_1"
    assert second_page[0][0] == "product_2"

    assert first_page[0][4] == pytest.approx(100.0)
    assert second_page[0][4] == pytest.approx(75.0)
