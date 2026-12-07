SELECT *
FROM {{ ref('customer_cohorts') }}
WHERE cohort_month IS NULL
   OR months_since_first_purchase IS NULL
   OR months_since_first_purchase < 0
   OR customers IS NULL
   OR customers <= 0
   OR retained_customers IS NULL
   OR retained_customers < 0
   OR retained_customers > customers
   OR retention_rate IS NULL
   OR retention_rate NOT BETWEEN 0 AND 100
   OR ABS(
        retention_rate
        - ROUND(
            100.0 * retained_customers / NULLIF(customers, 0),
            2
        )
   ) > 0.01