from typing import Any

from pipelines.warehouse.database_config import Database


class AnalyticsRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_segments(self) -> list[tuple[Any, ...]]:
        query = """
            SELECT
                segment,
                COUNT(*) AS customers,
                AVG(monetary) AS average_spending,
                AVG(frequency) AS average_frequency,
                AVG(recency) AS average_recency
            FROM analytics.customer_rfm
            GROUP BY segment
            ORDER BY average_recency DESC
        """

        return self.database.query(query)

    def get_customers(
        self,
        segment: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[tuple[Any, ...]]:
        query = """
            SELECT
                customer_unique_id,
                total_orders,
                total_items,
                total_spent,
                average_order_value,
                first_order_date,
                last_order_date,
                customer_lifetime_days
            FROM analytics.customer_metrics
        """

        params: list[Any] = []

        if segment:
            query = """
                SELECT
                    cm.customer_unique_id,
                    cm.total_orders,
                    cm.total_items,
                    cm.total_spent,
                    cm.average_order_value,
                    cm.first_order_date,
                    cm.last_order_date,
                    cm.customer_lifetime_days
                FROM analytics.customer_metrics AS cm
                INNER JOIN analytics.customer_rfm AS rfm
                    ON cm.customer_unique_id = rfm.customer_unique_id
                WHERE rfm.segment = ?
                ORDER BY cm.total_spent DESC
                LIMIT ? OFFSET ?
            """

            params = [segment, limit, offset]
        else:
            query += """
                ORDER BY total_spent DESC
                LIMIT ? OFFSET ?
            """

            params = [limit, offset]

        return self.database.query(query, params)

    def get_customer(self, customer_id: str) -> tuple[Any, ...] | None:
        query = """
            SELECT
                cm.customer_unique_id,
                cm.total_orders,
                cm.total_items,
                cm.total_spent,
                cm.average_order_value,
                cm.first_order_date,
                cm.last_order_date,
                cm.customer_lifetime_days,
                rfm.recency,
                rfm.frequency,
                rfm.monetary,
                rfm.recency_score,
                rfm.frequency_score,
                rfm.monetary_score,
                rfm.rfm_score,
                rfm.segment
            FROM analytics.customer_metrics AS cm
            LEFT JOIN analytics.customer_rfm AS rfm
                ON cm.customer_unique_id = rfm.customer_unique_id
            WHERE cm.customer_unique_id = ?
        """

        rows = self.database.query(query, [customer_id])

        return rows[0] if rows else None

    def get_kpis(self) -> tuple[Any, ...]:
        query = """
            SELECT
                COUNT(*) AS total_customers,
                COALESCE(SUM(total_orders), 0) AS total_orders,
                COALESCE(SUM(total_spent), 0) AS total_revenue,
                COALESCE(
                    SUM(total_spent) / NULLIF(SUM(total_orders), 0),
                    0
                ) AS average_order_value
            FROM analytics.customer_metrics
        """

        rows = self.database.query(query)

        return rows[0]

    def get_revenue(self) -> tuple[Any, ...]:
        query = """
            SELECT
                COALESCE(SUM(om.payment_value), 0) AS total_revenue,
                COUNT(DISTINCT om.order_id) AS total_orders,
                COALESCE(
                    SUM(om.payment_value)
                    / NULLIF(COUNT(DISTINCT om.order_id), 0),
                    0
                ) AS average_order_value
            FROM analytics.order_metrics AS om
            LEFT JOIN raw.orders AS o
                ON om.order_id = o.order_id
            WHERE o.order_status = 'delivered'
        """

        rows = self.database.query(query)

        return rows[0]

    def get_monthly_revenue(self) -> list[tuple[Any, ...]]:
        query = """
            SELECT
                DATE_TRUNC(
                    'month',
                    om.order_purchase_timestamp
                ) AS month,
                SUM(om.payment_value) AS revenue,
                COUNT(DISTINCT om.order_id) AS orders,
                SUM(om.payment_value)
                    / NULLIF(COUNT(DISTINCT om.order_id), 0)
                    AS average_order_value
            FROM analytics.order_metrics AS om
            LEFT JOIN raw.orders AS o
                ON om.order_id = o.order_id
            WHERE o.order_status = 'delivered'
                AND om.order_purchase_timestamp IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """

        return self.database.query(query)

    def get_products(
        self,
        category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Any, ...]:
        where_clause = "WHERE o.order_status = 'delivered'"
        params: list[Any] = []

        if category:
            where_clause += " AND p.product_category_name = ?"
            params.append(category)

        summary_query = f"""
            SELECT
                COUNT(DISTINCT oi.product_id) AS total_products,
                COUNT(*) AS total_items,
                COALESCE(SUM(oi.price), 0) AS total_revenue
            FROM raw.order_items AS oi
            INNER JOIN raw.orders AS o
                ON oi.order_id = o.order_id
            INNER JOIN raw.products AS p
                ON oi.product_id = p.product_id
            {where_clause}
        """

        summary = self.database.query(summary_query, params)

        products_query = f"""
            SELECT
                oi.product_id,
                p.product_category_name,
                COUNT(*) AS total_items,
                COUNT(DISTINCT oi.order_id) AS total_orders,
                SUM(oi.price) AS total_revenue,
                SUM(oi.freight_value) AS total_freight,
                AVG(oi.price) AS average_item_price
            FROM raw.order_items AS oi
            INNER JOIN raw.orders AS o
                ON oi.order_id = o.order_id
            INNER JOIN raw.products AS p
                ON oi.product_id = p.product_id
            {where_clause}
            GROUP BY
                oi.product_id,
                p.product_category_name
            ORDER BY total_revenue DESC
            LIMIT ? OFFSET ?
        """

        products = self.database.query(
            products_query,
            [*params, limit, offset],
        )

        return summary[0], products

    def get_product_categories(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[Any, ...]:
        summary_query = """
            SELECT
                COUNT(DISTINCT p.product_category_name)
            FROM raw.order_items AS oi
            INNER JOIN raw.orders AS o
                ON oi.order_id = o.order_id
            LEFT JOIN raw.products AS p
                ON oi.product_id = p.product_id
            WHERE o.order_status = 'delivered'
                AND p.product_category_name IS NOT NULL
        """
        summary = self.database.query(summary_query)

        categories_query = """
            SELECT
                p.product_category_name AS category,
                COUNT(*) AS total_items,
                COUNT(DISTINCT oi.order_id) AS total_orders,
                SUM(oi.price) AS total_revenue,
                SUM(oi.freight_value) AS total_freight
            FROM raw.order_items AS oi
            INNER JOIN raw.orders AS o
                ON oi.order_id = o.order_id
            LEFT JOIN raw.products AS p
                ON oi.product_id = p.product_id
            WHERE o.order_status = 'delivered'
                AND p.product_category_name IS NOT NULL
            GROUP BY p.product_category_name
            ORDER BY total_revenue DESC
            LIMIT ? OFFSET ?
        """

        categories = self.database.query(categories_query, [limit, offset])
        return summary[0], categories

    def get_customer_summary(self) -> tuple[Any, ...]:
        query = """
            SELECT
                COUNT(*) AS total_customers,
                COALESCE(SUM(total_spent), 0) AS total_revenue,
                COALESCE(AVG(total_spent), 0) AS average_spend,
                COALESCE(AVG(total_orders), 0) AS average_orders
            FROM analytics.customer_metrics
        """

        rows = self.database.query(query)

        return rows[0]

    def get_customer_cohorts(self) -> list[tuple[Any, ...]]:
        query = """
            SELECT
                cohort_month,
                months_since_first_purchase,
                customers,
                retained_customers,
                retention_rate
            FROM analytics.customer_cohorts
            ORDER BY
                cohort_month,
                months_since_first_purchase
        """

        return self.database.query(query)

    def get_cluster_distribution(self) -> list[tuple[Any, ...]]:
        query = """
            SELECT
                cluster_id,
                COUNT(*) AS customer_count,
                ROUND(
                    COUNT(*) * 100.0 /
                    SUM(COUNT(*)) OVER (),
                    2
                ) AS percentage
            FROM analytics.customer_clusters
            GROUP BY cluster_id
            ORDER BY cluster_id
        """

        return self.database.query(query)

    def get_cluster_model_metadata(self) -> tuple[Any, ...] | None:
        query = """
            SELECT DISTINCT
                model_name,
                model_version,
                model_alias,
                model_run_id,
                inference_timestamp,
                batch_id,
                source_table
            FROM analytics.customer_clusters
        """

        rows = self.database.query(query)

        if len(rows) > 1:
            raise RuntimeError("Multiple batch metadata records found in customer_clusters.")

        return rows[0] if rows else None

    def get_customer_cluster(
        self,
        customer_id: str,
    ) -> tuple[Any, ...] | None:
        query = """
            SELECT
                customer_unique_id,
                cluster_id,
                model_version,
                model_alias,
                inference_timestamp
            FROM analytics.customer_clusters
            WHERE customer_unique_id = ?
        """

        rows = self.database.query(query, [customer_id])

        return rows[0] if rows else None

    def get_cluster_customers(
        self,
        cluster_id: int,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[tuple[Any, ...]]]:
        count_query = """
            SELECT COUNT(*)
            FROM analytics.customer_clusters
            WHERE cluster_id = ?
        """

        count_rows = self.database.query(count_query, [cluster_id])
        total_customers = int(count_rows[0][0])

        customers_query = """
            SELECT
                cc.customer_unique_id,
                cc.cluster_id,
                cm.total_orders,
                cm.total_spent,
                rfm.recency,
                rfm.frequency,
                rfm.monetary
            FROM analytics.customer_clusters AS cc
            INNER JOIN analytics.customer_metrics AS cm
                ON cc.customer_unique_id = cm.customer_unique_id
            INNER JOIN analytics.customer_rfm AS rfm
                ON cc.customer_unique_id = rfm.customer_unique_id
            WHERE cc.cluster_id = ?
            ORDER BY
                cm.total_spent DESC,
                cc.customer_unique_id ASC
            LIMIT ? OFFSET ?
        """

        customers = self.database.query(
            customers_query,
            [cluster_id, limit, offset],
        )

        return total_customers, customers

    def get_rfm_cluster_comparison(self) -> list[tuple[Any, ...]]:
        query = """
            WITH comparison AS (
                SELECT
                    rfm.segment AS rfm_segment,
                    clusters.cluster_id,
                    COUNT(*) AS customer_count
                FROM analytics.customer_rfm AS rfm
                INNER JOIN analytics.customer_clusters AS clusters
                    ON rfm.customer_unique_id = clusters.customer_unique_id
                GROUP BY
                    rfm.segment,
                    clusters.cluster_id
            ),

            segment_totals AS (
                SELECT
                    rfm_segment,
                    SUM(customer_count) AS total_customers
                FROM comparison
                GROUP BY rfm_segment
            ),

            cluster_totals AS (
                SELECT
                    cluster_id,
                    SUM(customer_count) AS total_customers
                FROM comparison
                GROUP BY cluster_id
            )

            SELECT
                comparison.rfm_segment,
                comparison.cluster_id,
                comparison.customer_count,

                100.0 * comparison.customer_count
                    / NULLIF(segment_totals.total_customers, 0)
                    AS segment_percentage,

                100.0 * comparison.customer_count
                    / NULLIF(cluster_totals.total_customers, 0)
                    AS cluster_percentage

            FROM comparison

            INNER JOIN segment_totals
                ON comparison.rfm_segment = segment_totals.rfm_segment

            INNER JOIN cluster_totals
                ON comparison.cluster_id = cluster_totals.cluster_id

            ORDER BY
                comparison.rfm_segment,
                comparison.cluster_id
        """

        return self.database.query(query)

    def get_cluster_profiles(self) -> list[tuple[Any, ...]]:
        query = """
            WITH cluster_profiles AS (
                SELECT
                    clusters.cluster_id,

                    COUNT(*) AS customer_count,

                    AVG(rfm.recency) AS avg_recency,
                    MEDIAN(rfm.recency) AS median_recency,

                    AVG(rfm.frequency) AS avg_frequency,

                    AVG(rfm.monetary) AS avg_monetary,
                    MEDIAN(rfm.monetary) AS median_monetary,

                    SUM(rfm.monetary) AS total_revenue,

                    COUNT(*) FILTER (
                        WHERE rfm.frequency > 1
                    ) AS repeat_customers

                FROM analytics.customer_clusters AS clusters

                INNER JOIN analytics.customer_rfm AS rfm
                    ON clusters.customer_unique_id = rfm.customer_unique_id

                GROUP BY clusters.cluster_id
            )

            SELECT
                cluster_id,
                customer_count,

                avg_recency,
                median_recency,

                avg_frequency,

                avg_monetary,
                median_monetary,

                total_revenue,

                100.0 * total_revenue
                    / NULLIF(SUM(total_revenue) OVER (), 0)
                    AS revenue_share,

                100.0 * repeat_customers
                    / NULLIF(customer_count, 0)
                    AS repeat_customer_percentage

            FROM cluster_profiles

            ORDER BY cluster_id
        """

        return self.database.query(query)

    def get_rfm_cluster_profiles(self) -> list[tuple[Any, ...]]:
        query = """
            WITH comparison AS (
                SELECT
                    rfm.segment AS rfm_segment,
                    clusters.cluster_id,

                    COUNT(*) AS customer_count,

                    AVG(rfm.recency) AS avg_recency,
                    MEDIAN(rfm.recency) AS median_recency,

                    AVG(rfm.frequency) AS avg_frequency,

                    AVG(rfm.monetary) AS avg_monetary,
                    MEDIAN(rfm.monetary) AS median_monetary,

                    SUM(rfm.monetary) AS total_revenue,

                    COUNT(*) FILTER (
                        WHERE rfm.frequency > 1
                    ) AS repeat_customers

                FROM analytics.customer_rfm AS rfm

                INNER JOIN analytics.customer_clusters AS clusters
                    ON rfm.customer_unique_id = clusters.customer_unique_id

                GROUP BY
                    rfm.segment,
                    clusters.cluster_id
            ),

            segment_totals AS (
                SELECT
                    rfm_segment,
                    SUM(customer_count) AS segment_total
                FROM comparison
                GROUP BY rfm_segment
            ),

            cluster_totals AS (
                SELECT
                    cluster_id,
                    SUM(customer_count) AS cluster_total
                FROM comparison
                GROUP BY cluster_id
            )

            SELECT
                comparison.rfm_segment,
                comparison.cluster_id,
                comparison.customer_count,

                100.0 * comparison.customer_count
                    / NULLIF(segment_totals.segment_total, 0)
                    AS segment_percentage,

                100.0 * comparison.customer_count
                    / NULLIF(cluster_totals.cluster_total, 0)
                    AS cluster_percentage,

                comparison.avg_recency,
                comparison.median_recency,
                comparison.avg_frequency,
                comparison.avg_monetary,
                comparison.median_monetary,

                comparison.total_revenue,

                100.0 * comparison.total_revenue
                    / NULLIF(SUM(comparison.total_revenue) OVER (), 0)
                    AS revenue_share,

                100.0 * comparison.repeat_customers
                    / NULLIF(comparison.customer_count, 0)
                    AS repeat_customer_percentage

            FROM comparison

            INNER JOIN segment_totals
                ON comparison.rfm_segment = segment_totals.rfm_segment

            INNER JOIN cluster_totals
                ON comparison.cluster_id = cluster_totals.cluster_id

            ORDER BY
                comparison.rfm_segment,
                comparison.cluster_id
        """

        return self.database.query(query)
