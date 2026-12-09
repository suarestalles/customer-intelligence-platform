from pipelines.warehouse.database_config import Database


class CustomerChurnSnapshots:
    OBSERVATION_DAYS = 90

    def __init__(self, database: Database) -> None:
        self.database = database

    def build(self) -> None:
        self.database.create_schema("analytics")

        query = f"""
            CREATE OR REPLACE TABLE analytics.customer_churn_snapshots AS

            WITH delivered_orders AS (
                SELECT
                    o.order_id,
                    c.customer_unique_id,
                    CAST(o.order_purchase_timestamp AS DATE)
                        AS order_date

                FROM raw.orders AS o

                INNER JOIN raw.customers AS c
                    ON o.customer_id = c.customer_id

                WHERE o.order_purchase_timestamp IS NOT NULL
                  AND o.order_status = 'delivered'
            ),

            date_bounds AS (
                SELECT
                    MIN(order_date) AS min_order_date,
                    MAX(order_date) AS max_order_date

                FROM delivered_orders
            ),

            snapshot_dates AS (
                SELECT
                    LAST_DAY(snapshot_month)::DATE AS snapshot_date

                FROM date_bounds,

                LATERAL generate_series(
                    DATE_TRUNC('month', min_order_date),
                    DATE_TRUNC(
                        'month',
                        max_order_date
                            - INTERVAL '{self.OBSERVATION_DAYS} days'
                    ),
                    INTERVAL '1 month'
                ) AS dates(snapshot_month)

                WHERE LAST_DAY(snapshot_month)::DATE
                    <= max_order_date
                        - INTERVAL '{self.OBSERVATION_DAYS} days'
            ),

            order_metrics AS (
                SELECT
                    d.order_id,
                    d.customer_unique_id,
                    d.order_date,

                    COUNT(oi.order_item_id) AS total_items,

                    COALESCE(
                        SUM(oi.price),
                        0
                    ) AS order_value

                FROM delivered_orders AS d

                LEFT JOIN raw.order_items AS oi
                    ON d.order_id = oi.order_id

                GROUP BY
                    d.order_id,
                    d.customer_unique_id,
                    d.order_date
            ),

            historical_orders AS (
                SELECT
                    sd.snapshot_date,
                    om.order_id,
                    om.customer_unique_id,
                    om.order_date,
                    om.total_items,
                    om.order_value

                FROM snapshot_dates AS sd

                INNER JOIN order_metrics AS om
                    ON om.order_date <= sd.snapshot_date
            ),

            customer_features AS (
                SELECT
                    snapshot_date,
                    customer_unique_id,

                    -- Lifetime features
                    COUNT(DISTINCT order_id)
                        AS total_orders,

                    SUM(total_items)
                        AS total_items,

                    SUM(order_value)
                        AS total_spent,

                    AVG(order_value)
                        AS average_order_value,

                    MIN(order_date)
                        AS first_order_date,

                    MAX(order_date)
                        AS last_order_date,

                    DATE_DIFF(
                        'day',
                        MIN(order_date),
                        MAX(order_date)
                    ) AS customer_lifetime_days,

                    DATE_DIFF(
                        'day',
                        MAX(order_date),
                        snapshot_date
                    ) AS recency,

                    COUNT(DISTINCT order_id)
                        AS frequency,

                    SUM(order_value)
                        AS monetary,

                    -- Order frequency windows
                    COUNT(DISTINCT CASE
                        WHEN order_date >
                            snapshot_date - INTERVAL '30 days'
                        THEN order_id
                    END) AS orders_last_30_days,

                    COUNT(DISTINCT CASE
                        WHEN order_date >
                            snapshot_date - INTERVAL '90 days'
                        THEN order_id
                    END) AS orders_last_90_days,

                    COUNT(DISTINCT CASE
                        WHEN order_date >
                            snapshot_date - INTERVAL '180 days'
                        THEN order_id
                    END) AS orders_last_180_days,

                    COUNT(DISTINCT CASE
                        WHEN order_date >
                            snapshot_date - INTERVAL '180 days'
                         AND order_date <=
                            snapshot_date - INTERVAL '90 days'
                        THEN order_id
                    END) AS orders_previous_90_days,

                    -- Spending windows
                    COALESCE(
                        SUM(CASE
                            WHEN order_date >
                                snapshot_date - INTERVAL '30 days'
                            THEN order_value
                            ELSE 0
                        END),
                        0
                    ) AS spend_last_30_days,

                    COALESCE(
                        SUM(CASE
                            WHEN order_date >
                                snapshot_date - INTERVAL '90 days'
                            THEN order_value
                            ELSE 0
                        END),
                        0
                    ) AS spend_last_90_days,

                    COALESCE(
                        SUM(CASE
                            WHEN order_date >
                                snapshot_date - INTERVAL '180 days'
                            THEN order_value
                            ELSE 0
                        END),
                        0
                    ) AS spend_last_180_days,

                    COALESCE(
                        SUM(CASE
                            WHEN order_date >
                                snapshot_date - INTERVAL '180 days'
                             AND order_date <=
                                snapshot_date - INTERVAL '90 days'
                            THEN order_value
                            ELSE 0
                        END),
                        0
                    ) AS spend_previous_90_days

                FROM historical_orders

                GROUP BY
                    snapshot_date,
                    customer_unique_id
            ),

            future_orders AS (
                SELECT DISTINCT
                    sd.snapshot_date,
                    d.customer_unique_id

                FROM snapshot_dates AS sd

                INNER JOIN delivered_orders AS d
                    ON d.order_date > sd.snapshot_date
                   AND d.order_date <=
                       sd.snapshot_date
                           + INTERVAL '{self.OBSERVATION_DAYS} days'
            )

            SELECT
                cf.snapshot_date,
                cf.customer_unique_id,

                -- Existing features
                cf.total_orders,
                cf.total_items,
                cf.total_spent,
                cf.average_order_value,
                cf.first_order_date,
                cf.last_order_date,
                cf.customer_lifetime_days,
                cf.recency,
                cf.frequency,
                cf.monetary,

                -- New behavioral features
                cf.orders_last_30_days,
                cf.orders_last_90_days,
                cf.orders_last_180_days,
                cf.orders_previous_90_days,

                cf.spend_last_30_days,
                cf.spend_last_90_days,
                cf.spend_last_180_days,
                cf.spend_previous_90_days,

                -- Future label
                CASE
                    WHEN fo.customer_unique_id IS NULL
                        THEN 1
                    ELSE 0
                END AS churn

            FROM customer_features AS cf

            LEFT JOIN future_orders AS fo
                ON cf.snapshot_date = fo.snapshot_date
               AND cf.customer_unique_id = fo.customer_unique_id
        """

        self.database.execute(query)
