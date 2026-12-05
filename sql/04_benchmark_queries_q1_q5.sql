EXPLAIN (ANALYZE, BUFFERS)
SELECT
    TO_CHAR(o.order_date, 'YYYY-MM') AS month_label,
    COUNT(DISTINCT o.order_id)       AS completed_orders,
    SUM(oi.line_revenue)             AS total_revenue,
    SUM(oi.line_revenue - oi.line_cost) AS gross_profit
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
WHERE o.order_status = 'Completed'
GROUP BY TO_CHAR(o.order_date, 'YYYY-MM')
ORDER BY month_label;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    d.month_label,
    COUNT(DISTINCT f.order_id) AS completed_orders,
    SUM(f.gross_revenue)       AS total_revenue,
    SUM(f.gross_profit)        AS gross_profit
FROM dw.fact_sales f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE f.order_status = 'Completed'
GROUP BY d.month_label
ORDER BY d.month_label;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.category_name,
    SUM(oi.quantity)                    AS total_qty,
    SUM(oi.line_revenue)                AS total_revenue,
    SUM(oi.line_revenue - oi.line_cost) AS gross_profit,
    ROUND(100.0 * SUM(oi.line_revenue - oi.line_cost) / NULLIF(SUM(oi.line_revenue), 0), 2) AS margin_pct
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
JOIN oltp.products p     ON oi.product_id = p.product_id
JOIN oltp.categories c   ON p.category_id = c.category_id
WHERE o.order_status = 'Completed'
GROUP BY c.category_name
ORDER BY total_revenue DESC;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    dp.category_name,
    SUM(f.quantity)      AS total_qty,
    SUM(f.gross_revenue) AS total_revenue,
    SUM(f.gross_profit)  AS gross_profit,
    ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS margin_pct
FROM dw.fact_sales f
JOIN dw.dim_product dp ON f.product_key = dp.product_key
WHERE f.order_status = 'Completed'
GROUP BY dp.category_name
ORDER BY total_revenue DESC;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    b.brand_name,
    COUNT(DISTINCT o.order_id) AS orders,
    SUM(oi.line_revenue)       AS total_revenue
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
JOIN oltp.products p     ON oi.product_id = p.product_id
JOIN oltp.brands b       ON p.brand_id = b.brand_id
WHERE o.order_status = 'Completed'
GROUP BY b.brand_name
ORDER BY total_revenue DESC
LIMIT 10;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    dp.brand_name,
    COUNT(DISTINCT f.order_id) AS orders,
    SUM(f.gross_revenue)       AS total_revenue
FROM dw.fact_sales f
JOIN dw.dim_product dp ON f.product_key = dp.product_key
JOIN dw.dim_date d     ON f.date_key    = d.date_key
WHERE f.order_status = 'Completed'
GROUP BY dp.brand_name
ORDER BY total_revenue DESC
LIMIT 10;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    s.store_name,
    cu.segment,
    COUNT(DISTINCT o.order_id) AS completed_orders,
    SUM(oi.line_revenue)       AS total_revenue,
    ROUND(SUM(oi.line_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT o.order_id), 0), 0) AS aov
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
JOIN oltp.stores s       ON o.store_id = s.store_id
JOIN oltp.customers cu   ON o.customer_id = cu.customer_id
WHERE o.order_status = 'Completed'
GROUP BY s.store_name, cu.segment
ORDER BY s.store_name, total_revenue DESC;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    ds.store_name,
    dc.segment,
    COUNT(DISTINCT f.order_id) AS completed_orders,
    SUM(f.gross_revenue)       AS total_revenue,
    ROUND(SUM(f.gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_id), 0), 0) AS aov
FROM dw.fact_sales f
JOIN dw.dim_store ds    ON f.store_key    = ds.store_key
JOIN dw.dim_customer dc ON f.customer_key = dc.customer_key
WHERE f.order_status = 'Completed'
GROUP BY ds.store_name, dc.segment
ORDER BY ds.store_name, total_revenue DESC;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    EXTRACT(YEAR FROM o.order_date)::INT    AS yr,
    EXTRACT(QUARTER FROM o.order_date)::INT AS qtr,
    c.category_code,
    s.channel_type,
    SUM(oi.line_revenue)                    AS total_revenue,
    SUM(oi.line_revenue - oi.line_cost)     AS gross_profit
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
JOIN oltp.products p     ON oi.product_id = p.product_id
JOIN oltp.categories c   ON p.category_id = c.category_id
JOIN oltp.stores s       ON o.store_id = s.store_id
WHERE o.order_status = 'Completed'
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    d.year        AS yr,
    d.quarter     AS qtr,
    dp.category_code,
    ds.channel_type,
    SUM(f.gross_revenue) AS total_revenue,
    SUM(f.gross_profit)  AS gross_profit
FROM dw.fact_sales f
JOIN dw.dim_date d     ON f.date_key    = d.date_key
JOIN dw.dim_product dp ON f.product_key = dp.product_key
JOIN dw.dim_store ds   ON f.store_key   = ds.store_key
WHERE f.order_status = 'Completed'
GROUP BY d.year, d.quarter, dp.category_code, ds.channel_type
ORDER BY d.year, d.quarter, dp.category_code, ds.channel_type;
