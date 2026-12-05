INSERT INTO dw.dim_date (date_key, full_date, year, quarter, month, month_label)
SELECT
    CAST(TO_CHAR(d, 'YYYYMMDD') AS INTEGER) AS date_key,
    d::DATE                                  AS full_date,
    EXTRACT(YEAR FROM d)::SMALLINT           AS year,
    EXTRACT(QUARTER FROM d)::SMALLINT        AS quarter,
    EXTRACT(MONTH FROM d)::SMALLINT          AS month,
    TO_CHAR(d, 'YYYY-MM')                    AS month_label
FROM generate_series('2016-01-01'::DATE, '2026-12-31'::DATE, INTERVAL '1 day') AS d
ON CONFLICT (date_key) DO NOTHING;

INSERT INTO dw.dim_product (
    product_key, product_id, sku, product_name,
    category_code, category_name, brand_name, list_price, standard_cost
)
SELECT
    p.product_id, p.product_id, p.sku, p.product_name,
    c.category_code, c.category_name, b.brand_name,
    p.list_price, p.standard_cost
FROM oltp.products p
JOIN oltp.categories c ON p.category_id = c.category_id
JOIN oltp.brands b     ON p.brand_id    = b.brand_id
ON CONFLICT (product_key) DO UPDATE SET
    product_name  = EXCLUDED.product_name,
    category_code = EXCLUDED.category_code,
    category_name = EXCLUDED.category_name,
    brand_name    = EXCLUDED.brand_name,
    list_price    = EXCLUDED.list_price,
    standard_cost = EXCLUDED.standard_cost;

INSERT INTO dw.dim_customer (customer_key, customer_code, segment, city, region, registered_date)
SELECT customer_id, customer_code, segment, city, region, registered_date
FROM oltp.customers
ON CONFLICT (customer_key) DO UPDATE SET
    segment = EXCLUDED.segment,
    city    = EXCLUDED.city,
    region  = EXCLUDED.region;

INSERT INTO dw.dim_store (store_key, store_name, city, region, channel_type)
SELECT store_id, store_name, city, region, channel_type
FROM oltp.stores
ON CONFLICT (store_key) DO UPDATE SET
    store_name   = EXCLUDED.store_name,
    channel_type = EXCLUDED.channel_type;

INSERT INTO stg.dq_rejects (source_table, record_key, error_code, error_reason, raw_payload)
SELECT
    'oltp.order_items',
    oi.order_item_id::TEXT,
    CASE
        WHEN oi.unit_price IS NULL OR oi.line_revenue IS NULL THEN 'E2_NULL'
        WHEN dp.product_key IS NULL THEN 'E3_ORPHAN_FK'
        WHEN oi.quantity <= 0 OR oi.unit_price NOT BETWEEN 0.01 AND 100000000 THEN 'E4_DOMAIN'
        ELSE 'OTHER'
    END,
    'Vi pham quy tac kiem soat chat luong tai cong Staging',
    to_jsonb(oi)
FROM oltp.order_items oi
LEFT JOIN dw.dim_product dp ON oi.product_id = dp.product_id
WHERE oi.unit_price IS NULL
   OR oi.line_revenue IS NULL
   OR dp.product_key IS NULL
   OR oi.quantity <= 0
   OR oi.unit_price NOT BETWEEN 0.01 AND 100000000;

INSERT INTO dw.fact_sales (
    order_item_id, order_id, date_key, product_key, customer_key, store_key,
    order_status, quantity, gross_revenue, cost_of_goods, gross_profit
)
SELECT
    oi.order_item_id,
    o.order_id,
    CAST(TO_CHAR(o.order_date, 'YYYYMMDD') AS INTEGER) AS date_key,
    dp.product_key,
    o.customer_id,
    o.store_id,
    o.order_status,
    oi.quantity,
    oi.line_revenue,
    oi.line_cost,
    (oi.line_revenue - oi.line_cost) AS gross_profit
FROM oltp.order_items oi
JOIN oltp.orders o     ON oi.order_id = o.order_id
JOIN dw.dim_product dp ON oi.product_id = dp.product_id
WHERE oi.quantity > 0
  AND oi.line_revenue IS NOT NULL
  AND oi.unit_price BETWEEN 0.01 AND 100000000
ON CONFLICT (order_item_id) DO NOTHING;

ANALYZE oltp.categories;
ANALYZE oltp.brands;
ANALYZE oltp.products;
ANALYZE oltp.stores;
ANALYZE oltp.customers;
ANALYZE oltp.orders;
ANALYZE oltp.order_items;
ANALYZE oltp.payments;
ANALYZE dw.dim_date;
ANALYZE dw.dim_product;
ANALYZE dw.dim_customer;
ANALYZE dw.dim_store;
ANALYZE dw.fact_sales;

SELECT
    'OLTP (B0)' AS nguon,
    COUNT(DISTINCT o.order_id) AS tong_don_moi_tt,
    COUNT(oi.order_item_id)    AS tong_dong_chi_tiet,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS don_hoan_tat,
    SUM(CASE WHEN o.order_status = 'Completed' THEN oi.line_revenue ELSE 0 END) AS tong_doanh_thu,
    SUM(CASE WHEN o.order_status = 'Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END) AS tong_loi_nhuan
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
UNION ALL
SELECT
    'STAR (M1)' AS nguon,
    COUNT(DISTINCT order_id),
    COUNT(order_item_id),
    COUNT(DISTINCT CASE WHEN order_status = 'Completed' THEN order_id END),
    SUM(CASE WHEN order_status = 'Completed' THEN gross_revenue ELSE 0 END),
    SUM(CASE WHEN order_status = 'Completed' THEN gross_profit ELSE 0 END)
FROM dw.fact_sales
UNION ALL
SELECT
    'BAY JOIN PAYMENTS' AS nguon,
    COUNT(DISTINCT o.order_id),
    COUNT(*),
    COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END),
    SUM(CASE WHEN o.order_status = 'Completed' THEN oi.line_revenue ELSE 0 END),
    SUM(CASE WHEN o.order_status = 'Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END)
FROM oltp.orders o
JOIN oltp.order_items oi ON o.order_id = oi.order_id
JOIN oltp.payments p     ON o.order_id = p.order_id;
