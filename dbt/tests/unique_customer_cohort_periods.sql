SELECT
    cohort_month,
    months_since_first_purchase
FROM {{ ref('customer_cohorts') }}
GROUP BY
    cohort_month,
    months_since_first_purchase
HAVING COUNT(*) > 1