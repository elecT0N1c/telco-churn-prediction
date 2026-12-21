-- Run in high_risk_profile.sqlite from the first profile analysis.
-- Each output row is one band by contract cell. Rates are decimals in [0, 1].
WITH
band_members AS (
    SELECT customer_id, risk_level,
           dimension_key AS axis_key, dimension_order AS axis_order,
           group_key AS band_key, group_label AS band_label, group_order AS band_order
    FROM v_high_risk_profile_membership
    WHERE dimension_key IN ('tenure', 'monthly_charges')
),
contract_members AS (
    SELECT customer_id, group_key AS contract_key,
           group_label AS contract_label, group_order AS contract_order
    FROM v_high_risk_profile_membership
    WHERE dimension_key = 'contract'
),
bands AS (
    SELECT DISTINCT axis_key, axis_order, band_key, band_label, band_order FROM band_members
),
contracts AS (
    SELECT DISTINCT contract_key, contract_label, contract_order FROM contract_members
),
cell_counts AS (
    SELECT b.axis_key, b.band_key, c.contract_key,
           COUNT(DISTINCT b.customer_id) AS customer_count,
           COUNT(DISTINCT CASE WHEN b.risk_level = 'high' THEN b.customer_id END) AS high_risk_customer_count,
           COUNT(DISTINCT CASE WHEN s.actual_churn = 'Yes' THEN b.customer_id END) AS actual_churn_customer_count
    FROM band_members AS b
    JOIN contract_members AS c ON c.customer_id = b.customer_id
    JOIN customer_risk_scores AS s ON s.customer_id = b.customer_id
    GROUP BY b.axis_key, b.band_key, c.contract_key
)
SELECT b.axis_key, b.band_key, b.band_label, b.band_order,
       c.contract_key, c.contract_label, c.contract_order,
       COALESCE(t.customer_count, 0) AS customer_count,
       COALESCE(t.high_risk_customer_count, 0) AS high_risk_customer_count,
       1.0 * t.high_risk_customer_count / NULLIF(t.customer_count, 0) AS high_risk_rate,
       COALESCE(t.actual_churn_customer_count, 0) AS actual_churn_customer_count,
       1.0 * t.actual_churn_customer_count / NULLIF(t.customer_count, 0) AS actual_churn_rate
FROM bands AS b
CROSS JOIN contracts AS c
LEFT JOIN cell_counts AS t ON t.axis_key = b.axis_key
    AND t.band_key = b.band_key AND t.contract_key = c.contract_key
ORDER BY b.axis_order, b.band_order, c.contract_order;

-- Audit counts before aggregation to detect duplicate customer-dimension memberships.
WITH joined AS (
    SELECT b.dimension_key AS axis_key, b.customer_id, b.risk_level, s.actual_churn
    FROM v_high_risk_profile_membership AS b
    JOIN v_high_risk_profile_membership AS c
        ON c.customer_id = b.customer_id AND c.dimension_key = 'contract'
    JOIN customer_risk_scores AS s ON s.customer_id = b.customer_id
    WHERE b.dimension_key IN ('tenure', 'monthly_charges')
)
SELECT axis_key, COUNT(*) AS membership_rows,
       COUNT(DISTINCT customer_id) AS unique_customers,
       COUNT(*) - COUNT(DISTINCT customer_id) AS duplicate_memberships,
       COUNT(DISTINCT CASE WHEN risk_level = 'high' THEN customer_id END) AS high_risk_customers,
       COUNT(DISTINCT CASE WHEN actual_churn = 'Yes' THEN customer_id END) AS actual_churned_customers
FROM joined
GROUP BY axis_key
ORDER BY axis_key;
