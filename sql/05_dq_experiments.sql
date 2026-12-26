CREATE SCHEMA IF NOT EXISTS dq_exp;

DROP TABLE IF EXISTS dq_exp.fact_e1_dup;
DROP TABLE IF EXISTS dq_exp.fact_e2_null;
DROP TABLE IF EXISTS dq_exp.fact_e3_orphan;
DROP TABLE IF EXISTS dq_exp.fact_e4_domain;

CREATE TABLE dq_exp.fact_e1_dup AS
SELECT * FROM dw.fact_sales WHERE order_status = 'Completed';

INSERT INTO dq_exp.fact_e1_dup
SELECT * FROM (
    SELECT * FROM dw.fact_sales
    WHERE order_status = 'Completed'
    ORDER BY (order_item_id::BIGINT * 2654435761) % 100003
    LIMIT GREATEST(1, ROUND((SELECT COUNT(*) FROM dw.fact_sales WHERE order_status = 'Completed') * 0.03)::INT)
) sub;

CREATE TABLE dq_exp.fact_e2_null AS
SELECT * FROM dw.fact_sales WHERE order_status = 'Completed';

UPDATE dq_exp.fact_e2_null
SET gross_revenue = NULL, gross_profit = NULL
WHERE order_item_id IN (
    SELECT order_item_id FROM dw.fact_sales
    WHERE order_status = 'Completed'
    ORDER BY (order_item_id::BIGINT * 1597334677) % 100003
    LIMIT GREATEST(1, ROUND((SELECT COUNT(*) FROM dw.fact_sales WHERE order_status = 'Completed') * 0.025)::INT)
);

CREATE TABLE dq_exp.fact_e3_orphan AS
SELECT * FROM dw.fact_sales WHERE order_status = 'Completed';

UPDATE dq_exp.fact_e3_orphan
SET product_key = -999
WHERE order_item_id IN (
    SELECT order_item_id FROM dw.fact_sales
    WHERE order_status = 'Completed'
    ORDER BY (order_item_id::BIGINT * 1103515245) % 100003
    LIMIT GREATEST(1, ROUND((SELECT COUNT(*) FROM dw.fact_sales WHERE order_status = 'Completed') * 0.02)::INT)
);

CREATE TABLE dq_exp.fact_e4_domain AS
SELECT * FROM dw.fact_sales WHERE order_status = 'Completed';

WITH cnt AS (
    SELECT GREATEST(2, ROUND(COUNT(*) * 0.01)::INT) AS n
    FROM dw.fact_sales WHERE order_status = 'Completed'
),
picked AS (
    SELECT f.order_item_id, ROW_NUMBER() OVER (ORDER BY (f.order_item_id::BIGINT * 214013) % 100003) AS rn, c.n
    FROM dw.fact_sales f CROSS JOIN cnt c
    WHERE f.order_status = 'Completed'
    LIMIT (SELECT n FROM cnt)
)
UPDATE dq_exp.fact_e4_domain f
SET gross_revenue = CASE WHEN p.rn <= (p.n / 2) THEN f.gross_revenue * 10 ELSE -f.gross_revenue END,
    gross_profit  = CASE WHEN p.rn <= (p.n / 2) THEN (f.gross_revenue * 10) - f.cost_of_goods ELSE (-f.gross_revenue) - f.cost_of_goods END,
    quantity      = CASE WHEN p.rn <= (p.n / 2) THEN f.quantity ELSE -f.quantity END
FROM picked p
WHERE f.order_item_id = p.order_item_id;
