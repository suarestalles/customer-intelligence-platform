
WITH reference_date AS (
    SELECT
        MAX(last_order_date) AS max_order_date
    FROM {{ ref('customer_metrics') }}
),

rfm AS (
    SELECT
        cm.customer_unique_id,

        DATE_DIFF(
            'day',
            CAST(cm.last_order_date AS DATE),
            CAST(reference_date.max_order_date AS DATE)
        ) AS recency,

        cm.total_orders AS frequency,
        cm.total_spent AS monetary

    FROM {{ ref('customer_metrics') }} AS cm

    CROSS JOIN reference_date

    WHERE cm.total_orders > 0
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

        NTILE(5) OVER (
            ORDER BY frequency ASC, customer_unique_id ASC
        ) AS frequency_score,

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
        WHEN (
            recency_score
            + frequency_score
            + monetary_score
        ) >= 13
            THEN 'Champions'

        WHEN (
            recency_score
            + frequency_score
            + monetary_score
        ) >= 10
            THEN 'Loyal Customers'

        WHEN (
            recency_score
            + frequency_score
            + monetary_score
        ) >= 7
            THEN 'Potential Loyalists'

        WHEN (
            recency_score
            + frequency_score
            + monetary_score
        ) >= 4
            THEN 'At Risk'

        ELSE 'Lost'
    END AS segment

FROM scores
