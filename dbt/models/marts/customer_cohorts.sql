WITH customer_orders AS (
    SELECT DISTINCT
        c.customer_unique_id,

        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS purchase_month

    FROM {{ ref('stg_orders') }} AS o

    INNER JOIN {{ ref('stg_customers') }} AS c
        ON o.customer_id = c.customer_id

    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp IS NOT NULL
),

customer_first_purchase AS (
    SELECT
        customer_unique_id,
        MIN(purchase_month) AS cohort_month

    FROM customer_orders

    GROUP BY customer_unique_id
),

customer_activity AS (
    SELECT
        co.customer_unique_id,
        fp.cohort_month,
        co.purchase_month,

        DATE_DIFF(
            'month',
            fp.cohort_month,
            co.purchase_month
        ) AS months_since_first_purchase

    FROM customer_orders AS co

    INNER JOIN customer_first_purchase AS fp
        ON co.customer_unique_id = fp.customer_unique_id
),

cohort_activity AS (
    SELECT
        cohort_month,
        months_since_first_purchase,
        COUNT(DISTINCT customer_unique_id) AS retained_customers

    FROM customer_activity

    GROUP BY
        cohort_month,
        months_since_first_purchase
),

cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS customers

    FROM customer_first_purchase

    GROUP BY cohort_month
)

SELECT
    ca.cohort_month,
    ca.months_since_first_purchase,
    cs.customers,
    ca.retained_customers,

    ROUND(
        100.0 * ca.retained_customers / cs.customers,
        2
    ) AS retention_rate

FROM cohort_activity AS ca

INNER JOIN cohort_sizes AS cs
    ON ca.cohort_month = cs.cohort_month