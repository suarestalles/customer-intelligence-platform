from pipelines.warehouse.database_config import Database


class CustomerRFM:
    def __init__(self, database: Database) -> None:
        self.database = database

    def build(self) -> None:
        self.database.create_schema("analytics")

        query = """
            CREATE OR REPLACE TABLE analytics.customer_rfm AS

            WITH reference_date AS (
                SELECT
                    MAX(last_order_date) AS max_order_date
                FROM analytics.customer_metrics
            ),

            rfm AS (
                SELECT
                    customer_unique_id,

                    DATE_DIFF(
                        'day',
                        CAST(last_order_date AS DATE),
                        CAST(max_order_date AS DATE)
                    ) AS recency,

                    total_orders AS frequency,
                    total_spent AS monetary

                FROM analytics.customer_metrics
                CROSS JOIN reference_date
                WHERE total_orders > 0
            ),

            scores AS (
                SELECT
                    customer_unique_id,
                    recency,
                    frequency,
                    monetary,

                    NTILE(5) OVER (
                        ORDER BY recency DESC, customer_unique_id ASC
                    ) AS recency_score,

                    CASE
                        WHEN frequency = 1 THEN 1
                        WHEN frequency = 2 THEN 2
                        WHEN frequency = 3 THEN 3
                        WHEN frequency BETWEEN 4 AND 5 THEN 4
                        ELSE 5
                    END AS frequency_score,

                    NTILE(5) OVER (
                        ORDER BY monetary ASC, customer_unique_id ASC
                    ) AS monetary_score

                FROM rfm
            )

            SELECT
                *,

                recency_score
                + frequency_score
                + monetary_score AS rfm_score,

                CASE
                    WHEN recency_score >= 4
                        AND frequency_score >= 4
                        AND monetary_score >= 4
                        THEN 'Champions'

                    WHEN recency_score >= 3
                        AND frequency_score >= 2
                        AND monetary_score >= 4
                        THEN 'Loyal High Value'

                    WHEN recency_score >= 3
                        AND frequency_score = 1
                        AND monetary_score >= 4
                        THEN 'High Value One-Time'

                    WHEN recency_score >= 4
                        AND frequency_score = 1
                        AND monetary_score <= 3
                        THEN 'Recent One-Time Buyers'

                    WHEN recency_score <= 2
                        AND monetary_score >= 4
                        THEN 'At Risk High Value'

                    WHEN recency_score <= 2
                        AND monetary_score <= 3
                        THEN 'Low Value Inactive'

                    ELSE 'Other / Developing'
                END AS segment

            FROM scores
        """

        self.database.execute(query)
