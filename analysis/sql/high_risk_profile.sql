-- SQLite workload for the six single-dimension customer risk profiles.
-- Import one row per customer into customer_risk_scores before querying the views.
-- High risk uses the approved classification threshold, p >= 0.342.

CREATE TABLE IF NOT EXISTS customer_risk_scores (
    customer_id TEXT NOT NULL PRIMARY KEY CHECK (length(trim(customer_id)) > 0),
    contract TEXT NOT NULL,
    tenure INTEGER NOT NULL CHECK (tenure >= 0),
    internet_service TEXT NOT NULL,
    tech_support TEXT NOT NULL,
    payment_method TEXT NOT NULL,
    monthly_charges REAL NOT NULL CHECK (monthly_charges >= 0),
    risk_level TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
    churn_probability REAL NOT NULL CHECK (churn_probability BETWEEN 0.0 AND 1.0),
    predicted_churn TEXT NOT NULL CHECK (predicted_churn IN ('No', 'Yes')),
    actual_churn TEXT NOT NULL CHECK (actual_churn IN ('No', 'Yes')),
    dataset_source TEXT NOT NULL CHECK (dataset_source IN ('train_oof', 'test_final')),
    CHECK ((risk_level = 'high') = (predicted_churn = 'Yes')),
    CHECK ((risk_level = 'high') = (churn_probability >= 0.342))
) STRICT;

CREATE VIEW IF NOT EXISTS v_high_risk_overview AS
WITH totals AS (
    SELECT
        COUNT(DISTINCT customer_id) AS customer_count,
        COUNT(DISTINCT CASE WHEN risk_level = 'high' THEN customer_id END) AS high_risk_customer_count
    FROM customer_risk_scores
)
SELECT
    customer_count,
    high_risk_customer_count,
    1.0 * high_risk_customer_count / NULLIF(customer_count, 0) AS high_risk_rate,
    0.342 AS risk_threshold
FROM totals;

CREATE VIEW IF NOT EXISTS v_high_risk_profile_membership AS
WITH
dimensions(dimension_key, dimension_label, dimension_order) AS (
    VALUES
        ('contract', '合同类型', 1),
        ('tenure', '入网时长', 2),
        ('internet_service', '互联网服务', 3),
        ('tech_support', '技术支持', 4),
        ('payment_method', '支付方式', 5),
        ('monthly_charges', '月费区间', 6)
),
groups(dimension_key, group_key, group_label, group_order) AS (
    VALUES
        ('contract', 'Month-to-month', '按月合同', 1),
        ('contract', 'One year', '一年期合同', 2),
        ('contract', 'Two year', '两年期合同', 3),
        ('tenure', '0-6', '0–6 个月', 1),
        ('tenure', '7-12', '7–12 个月', 2),
        ('tenure', '13-24', '13–24 个月', 3),
        ('tenure', '25-36', '25–36 个月', 4),
        ('tenure', '37-48', '37–48 个月', 5),
        ('tenure', '49-60', '49–60 个月', 6),
        ('tenure', '61+', '61 个月及以上', 7),
        ('internet_service', 'DSL', 'DSL', 1),
        ('internet_service', 'Fiber optic', '光纤', 2),
        ('internet_service', 'No', '无互联网服务', 3),
        ('tech_support', 'No', '未订购技术支持', 1),
        ('tech_support', 'Yes', '已订购技术支持', 2),
        ('tech_support', 'No internet service', '无互联网服务（技术支持不适用）', 3),
        ('payment_method', 'Electronic check', '电子支票', 1),
        ('payment_method', 'Mailed check', '邮寄支票', 2),
        ('payment_method', 'Bank transfer (automatic)', '自动银行转账', 3),
        ('payment_method', 'Credit card (automatic)', '自动信用卡', 4),
        ('monthly_charges', 'monthly_1', '≤25.05', 1),
        ('monthly_charges', 'monthly_2', '>25.05 至 58.83', 2),
        ('monthly_charges', 'monthly_3', '>58.83 至 79.10', 3),
        ('monthly_charges', 'monthly_4', '>79.10 至 94.25', 4),
        ('monthly_charges', 'monthly_5', '>94.25', 5)
),
binned AS (
    SELECT
        customer_id, risk_level, contract, internet_service, tech_support, payment_method,
        CASE
            WHEN tenure <= 6 THEN '0-6'
            WHEN tenure <= 12 THEN '7-12'
            WHEN tenure <= 24 THEN '13-24'
            WHEN tenure <= 36 THEN '25-36'
            WHEN tenure <= 48 THEN '37-48'
            WHEN tenure <= 60 THEN '49-60'
            ELSE '61+'
        END AS tenure_group,
        CASE
            WHEN monthly_charges <= 25.05 THEN 'monthly_1'
            WHEN monthly_charges <= 58.83 THEN 'monthly_2'
            WHEN monthly_charges <= 79.10 THEN 'monthly_3'
            WHEN monthly_charges <= 94.25 THEN 'monthly_4'
            ELSE 'monthly_5'
        END AS monthly_group
    FROM customer_risk_scores
),
members AS (
    SELECT customer_id, risk_level, 'contract' AS dimension_key, contract AS group_key FROM binned
    UNION ALL
    SELECT customer_id, risk_level, 'tenure', tenure_group FROM binned
    UNION ALL
    SELECT customer_id, risk_level, 'internet_service', internet_service FROM binned
    UNION ALL
    SELECT customer_id, risk_level, 'tech_support', tech_support FROM binned
    UNION ALL
    SELECT customer_id, risk_level, 'payment_method', payment_method FROM binned
    UNION ALL
    SELECT customer_id, risk_level, 'monthly_charges', monthly_group FROM binned
)
SELECT
    m.customer_id,
    m.risk_level,
    m.dimension_key,
    d.dimension_label,
    d.dimension_order,
    m.group_key,
    COALESCE(g.group_label, m.group_key) AS group_label,
    COALESCE(g.group_order, 999) AS group_order
FROM members AS m
JOIN dimensions AS d ON d.dimension_key = m.dimension_key
LEFT JOIN groups AS g
    ON g.dimension_key = m.dimension_key AND g.group_key = m.group_key;

CREATE VIEW IF NOT EXISTS v_high_risk_profile AS
WITH counts AS (
    SELECT
        dimension_key, dimension_label, dimension_order, group_key, group_label, group_order,
        COUNT(DISTINCT customer_id) AS customer_count,
        COUNT(DISTINCT CASE WHEN risk_level = 'high' THEN customer_id END) AS high_risk_customer_count
    FROM v_high_risk_profile_membership
    GROUP BY dimension_key, dimension_label, dimension_order, group_key, group_label, group_order
)
SELECT
    c.*,
    1.0 * c.high_risk_customer_count / NULLIF(c.customer_count, 0) AS high_risk_rate,
    1.0 * c.high_risk_customer_count / NULLIF(o.high_risk_customer_count, 0) AS high_risk_share
FROM counts AS c
CROSS JOIN v_high_risk_overview AS o;

CREATE VIEW IF NOT EXISTS v_high_risk_dimension_audit AS
WITH membership_audit AS (
    SELECT
        dimension_key,
        COUNT(*) AS membership_rows,
        COUNT(DISTINCT customer_id) AS distinct_customers,
        COUNT(*) - COUNT(DISTINCT customer_id) AS duplicate_memberships,
        COUNT(DISTINCT CASE WHEN risk_level = 'high' THEN customer_id END) AS distinct_high_risk_customers
    FROM v_high_risk_profile_membership
    GROUP BY dimension_key
),
profile_audit AS (
    SELECT
        dimension_key,
        dimension_order,
        COUNT(*) AS profile_groups,
        SUM(customer_count) AS profile_customer_count,
        SUM(high_risk_customer_count) AS profile_high_risk_count,
        SUM(high_risk_share) AS high_risk_share_sum
    FROM v_high_risk_profile
    GROUP BY dimension_key, dimension_order
)
SELECT m.*, p.dimension_order, p.profile_groups, p.profile_customer_count,
       p.profile_high_risk_count, p.high_risk_share_sum
FROM membership_audit AS m
JOIN profile_audit AS p ON p.dimension_key = m.dimension_key;

-- Result tables for Power BI.
SELECT * FROM v_high_risk_overview;
SELECT * FROM v_high_risk_profile ORDER BY dimension_order, group_order, group_label;

-- Each dimension must cover the source population once.
SELECT * FROM v_high_risk_dimension_audit ORDER BY dimension_order;
SELECT customer_id, COUNT(*) AS source_rows
FROM customer_risk_scores
GROUP BY customer_id
HAVING COUNT(*) <> 1;
SELECT customer_id, dimension_key, COUNT(*) AS membership_rows
FROM v_high_risk_profile_membership
GROUP BY customer_id, dimension_key
HAVING COUNT(*) <> 1;
