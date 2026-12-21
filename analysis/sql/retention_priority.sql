-- SQLite. Import the test_final partition into test_customer_risk_scores.
-- Counts and score totals use the unique customer key and fixed business weights.

CREATE TABLE IF NOT EXISTS test_customer_risk_scores (
    customer_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(customer_id)) > 0),
    dataset_source TEXT NOT NULL CHECK (dataset_source = 'test_final'),
    churn_probability REAL NOT NULL CHECK (churn_probability BETWEEN 0.0 AND 1.0),
    risk_level TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
    predicted_churn TEXT NOT NULL CHECK (predicted_churn IN ('No', 'Yes')),
    actual_churn TEXT NOT NULL CHECK (actual_churn IN ('No', 'Yes')),
    monthly_charge_cents INTEGER NOT NULL CHECK (monthly_charge_cents >= 0),
    tenure INTEGER NOT NULL CHECK (tenure >= 0),
    contract TEXT NOT NULL CHECK (contract IN ('Month-to-month', 'One year', 'Two year')),
    internet_service TEXT NOT NULL,
    online_security TEXT NOT NULL,
    online_backup TEXT NOT NULL,
    device_protection TEXT NOT NULL,
    tech_support TEXT NOT NULL,
    streaming_tv TEXT NOT NULL,
    streaming_movies TEXT NOT NULL,
    CHECK ((risk_level = 'high') = (churn_probability >= 0.342)),
    CHECK ((predicted_churn = 'Yes') = (risk_level = 'high'))
) STRICT;

CREATE VIEW IF NOT EXISTS v_retention_rules AS
SELECT
    1825 AS monthly_min_cents, 11680 AS monthly_max_cents, 72 AS tenure_max_months,
    0.60 AS monthly_value_weight, 0.20 AS tenure_value_weight,
    0.10 AS contract_value_weight, 0.10 AS service_value_weight,
    0.70 AS risk_weight, 0.30 AS value_weight;

CREATE VIEW IF NOT EXISTS v_test_retention_scores AS
WITH inputs AS (
    SELECT s.*,
           (online_security = 'Yes') + (online_backup = 'Yes') +
           (device_protection = 'Yes') + (tech_support = 'Yes') +
           (streaming_tv = 'Yes') + (streaming_movies = 'Yes') AS active_service_count
    FROM test_customer_risk_scores AS s
),
components AS (
    SELECT i.*,
           1.0 * i.monthly_charge_cents / 100 AS monthly_charges,
           100.0 * i.churn_probability AS risk_score,
           MIN(1.0, MAX(0.0, 1.0 * (i.monthly_charge_cents - r.monthly_min_cents) /
               (r.monthly_max_cents - r.monthly_min_cents))) AS monthly_component,
           MIN(1.0, MAX(0.0, 1.0 * i.tenure / r.tenure_max_months)) AS tenure_component,
           CASE i.contract
               WHEN 'Month-to-month' THEN 0.0 WHEN 'One year' THEN 0.5 WHEN 'Two year' THEN 1.0
           END AS contract_component,
           1.0 * i.active_service_count / 6 AS service_component
    FROM inputs AS i
    CROSS JOIN v_retention_rules AS r
),
customer_value AS (
    SELECT c.*,
           100.0 * (r.monthly_value_weight * c.monthly_component
                  + r.tenure_value_weight * c.tenure_component
                  + r.contract_value_weight * c.contract_component
                  + r.service_value_weight * c.service_component) AS customer_value_score
    FROM components AS c
    CROSS JOIN v_retention_rules AS r
)
SELECT v.*,
       r.risk_weight * v.risk_score + r.value_weight * v.customer_value_score AS retention_priority_score
FROM customer_value AS v
CROSS JOIN v_retention_rules AS r;

-- Continuous sample quartiles use the position 1 + (n - 1) * quantile.
CREATE VIEW IF NOT EXISTS v_test_retention_quartiles AS
WITH ordered AS (
    SELECT retention_priority_score AS score,
           ROW_NUMBER() OVER (ORDER BY retention_priority_score, customer_id) AS score_index
    FROM v_test_retention_scores
),
sample_size AS (SELECT COUNT(*) AS n FROM ordered),
points(quantile) AS (VALUES (0.25), (0.50), (0.75)),
positions AS (
    SELECT p.quantile, s.n, 1.0 + (s.n - 1) * p.quantile AS position
    FROM points AS p
    CROSS JOIN sample_size AS s
),
cutoffs AS (
    SELECT p.quantile, lo.score + (p.position - CAST(p.position AS INTEGER)) * (hi.score - lo.score) AS cutoff
    FROM positions AS p
    JOIN ordered AS lo ON lo.score_index = CAST(p.position AS INTEGER)
    JOIN ordered AS hi ON hi.score_index = MIN(CAST(p.position AS INTEGER) + 1, p.n)
)
SELECT MAX(CASE WHEN quantile = 0.25 THEN cutoff END) AS q25,
       MAX(CASE WHEN quantile = 0.50 THEN cutoff END) AS q50,
       MAX(CASE WHEN quantile = 0.75 THEN cutoff END) AS q75
FROM cutoffs;

CREATE VIEW IF NOT EXISTS v_test_retention_customers AS
WITH tiered AS (
    SELECT s.*,
           CASE
               WHEN s.retention_priority_score >= q.q75 THEN 1
               WHEN s.retention_priority_score >= q.q50 THEN 2
               WHEN s.retention_priority_score >= q.q25 THEN 3
               ELSE 4
           END AS priority_order
    FROM v_test_retention_scores AS s
    CROSS JOIN v_test_retention_quartiles AS q
)
SELECT customer_id AS customerID,
       'P' || priority_order AS priority_level,
       priority_order,
       ROW_NUMBER() OVER (ORDER BY retention_priority_score DESC, churn_probability DESC, customer_id) AS priority_rank,
       ROW_NUMBER() OVER (ORDER BY churn_probability DESC, monthly_charge_cents DESC, customer_id) AS risk_rank,
       dataset_source, risk_level, predicted_churn, actual_churn, churn_probability, risk_score,
       monthly_charges, tenure, contract, internet_service,
       online_security, online_backup, device_protection, tech_support, streaming_tv, streaming_movies,
       active_service_count, monthly_component, tenure_component, contract_component, service_component,
       customer_value_score, retention_priority_score,
       COALESCE(
           NULLIF(TRIM(
               (CASE WHEN tenure <= 6 THEN '入网0–6个月 | ' ELSE '' END) ||
               (CASE WHEN contract = 'Month-to-month' THEN '按月合同 | ' ELSE '' END) ||
               (CASE WHEN internet_service = 'Fiber optic' AND tech_support = 'No'
                     THEN '光纤且未订购技术支持 | ' ELSE '' END),
           ' |'), ''),
           '常规回访'
       ) AS contact_tags
FROM tiered;

CREATE VIEW IF NOT EXISTS v_test_retention_summary AS
SELECT
    priority_level,
    priority_order,
    COUNT(*) AS customer_count,
    1.0 * COUNT(*) / NULLIF((SELECT COUNT(*) FROM v_test_retention_customers), 0) AS customer_share,
    AVG(churn_probability) AS mean_churn_probability,
    AVG(customer_value_score) AS mean_customer_value_score,
    AVG(retention_priority_score) AS mean_retention_priority_score,
    1.0 * SUM(CAST(ROUND(monthly_charges * 100) AS INTEGER)) / 100 AS monthly_charges_total,
    SUM(risk_level = 'high') AS high_risk_customers,
    SUM(risk_level = 'medium') AS medium_risk_customers,
    SUM(risk_level = 'low') AS low_risk_customers
FROM v_test_retention_customers
GROUP BY priority_level, priority_order;

-- Export these result sets to the customer and summary tables.
SELECT * FROM v_test_retention_customers ORDER BY priority_rank;
SELECT * FROM v_test_retention_summary ORDER BY priority_order;
SELECT * FROM v_test_retention_quartiles;

-- Example contact-capacity filters.
WITH budgets(contact_capacity) AS (VALUES (50), (100), (200))
SELECT b.contact_capacity, COUNT(c.customerID) AS selected_customers,
       SUM(c.risk_level = 'high') AS high_risk_customers,
       SUM(c.risk_level = 'medium') AS medium_risk_customers,
       SUM(c.risk_level = 'low') AS low_risk_customers
FROM budgets AS b
JOIN v_test_retention_customers AS c ON c.priority_rank <= b.contact_capacity
GROUP BY b.contact_capacity
ORDER BY b.contact_capacity;
