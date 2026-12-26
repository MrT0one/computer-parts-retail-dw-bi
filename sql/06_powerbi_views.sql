CREATE OR REPLACE VIEW dw.vw_kpi_summary AS
WITH cust_orders AS (
    SELECT customer_key, COUNT(DISTINCT order_id) AS ord_cnt
    FROM dw.fact_sales
    WHERE order_status = 'Completed'
    GROUP BY customer_key
)
SELECT
    SUM(f.gross_revenue) AS total_net_revenue_brl,
    COUNT(DISTINCT f.order_id) AS completed_orders,
    ROUND(SUM(f.gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS aov_brl,
    SUM(f.gross_profit) AS total_gross_profit_brl,
    ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS gross_margin_pct,
    (SELECT COUNT(*) FROM cust_orders WHERE ord_cnt >= 2) AS repeat_customers,
    (SELECT COUNT(*) FROM cust_orders) AS total_purchasing_customers,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM cust_orders WHERE ord_cnt >= 2)
        / NULLIF((SELECT COUNT(*) FROM cust_orders), 0), 2
    ) AS repeat_customer_rate_pct
FROM dw.fact_sales f
WHERE f.order_status = 'Completed';

CREATE OR REPLACE VIEW dw.vw_monthly_trend AS
SELECT
    d.year,
    d.quarter,
    d.month,
    d.month_label,
    COUNT(DISTINCT f.order_id) AS completed_orders,
    SUM(f.gross_revenue)       AS revenue_brl,
    SUM(f.gross_profit)        AS gross_profit_brl,
    ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS gross_margin_pct
FROM dw.fact_sales f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE f.order_status = 'Completed'
GROUP BY d.year, d.quarter, d.month, d.month_label
ORDER BY d.month_label;

CREATE OR REPLACE VIEW dw.vw_category_performance AS
SELECT
    dp.category_code,
    dp.category_name,
    SUM(f.quantity)      AS total_qty,
    SUM(f.gross_revenue) AS revenue_brl,
    SUM(f.gross_profit)  AS gross_profit_brl,
    ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS gross_margin_pct
FROM dw.fact_sales f
JOIN dw.dim_product dp ON f.product_key = dp.product_key
WHERE f.order_status = 'Completed'
GROUP BY dp.category_code, dp.category_name
ORDER BY revenue_brl DESC;

CREATE OR REPLACE VIEW dw.vw_store_channel_performance AS
SELECT
    ds.store_key,
    ds.store_name,
    ds.channel_type,
    COUNT(DISTINCT f.order_id) AS completed_orders,
    SUM(f.gross_revenue)       AS revenue_brl,
    SUM(f.gross_profit)        AS gross_profit_brl,
    ROUND(SUM(f.gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS aov_brl,
    ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS gross_margin_pct
FROM dw.fact_sales f
JOIN dw.dim_store ds ON f.store_key = ds.store_key
WHERE f.order_status = 'Completed'
GROUP BY ds.store_key, ds.store_name, ds.channel_type
ORDER BY revenue_brl DESC;
