
WITH delivered_orders AS (
    SELECT
        order_id,
        customer_id,
        total_items,
        payment_value,
        order_purchase_timestamp
    FROM {{ ref('order_metrics') }}
    WHERE order_status = 'delivered'
)

SELECT
    c.customer_unique_id,

    COUNT(d.order_id) AS total_orders,

    COALESCE(SUM(d.total_items), 0) AS total_items,

    COALESCE(SUM(d.payment_value), 0) AS total_spent,

    COALESCE(
        AVG(d.payment_value),
        0
    ) AS average_order_value,

    MIN(d.order_purchase_timestamp) AS first_order_date,

    MAX(d.order_purchase_timestamp) AS last_order_date,

    DATE_DIFF(
        'day',
        MIN(d.order_purchase_timestamp),
        MAX(d.order_purchase_timestamp)
    ) AS customer_lifetime_days

FROM {{ source('raw', 'customers') }} AS c

LEFT JOIN delivered_orders AS d
    ON c.customer_id = d.customer_id

GROUP BY c.customer_unique_id
