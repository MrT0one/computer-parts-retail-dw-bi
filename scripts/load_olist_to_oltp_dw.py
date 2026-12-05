#!/usr/bin/env python3
import os
import time
import psycopg2

def _load_dotenv():
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_dotenv()

PG_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "port": int(os.environ.get("PGPORT", "5432")),
    "dbname": os.environ.get("PGDATABASE", "retail_dw"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", "123"),
}

def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    t0 = time.perf_counter()
    with psycopg2.connect(**PG_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('olist_stg.orders')")
            if not cur.fetchone()[0]:
                raise RuntimeError("Chua co du lieu trong olist_stg. Hay chay download_olist_macos.sh truoc.")
            for fn in ("01_oltp_ddl.sql", "02_dw_ddl.sql"):
                with open(os.path.join(root, "sql", fn), encoding="utf-8") as f:
                    cur.execute(f.read())
            cur.execute("""
                INSERT INTO oltp.categories (category_id, category_code, category_name, target_margin)
                SELECT ROW_NUMBER() OVER (ORDER BY cat) AS category_id,
                       'CAT_' || LPAD(ROW_NUMBER() OVER (ORDER BY cat)::TEXT, 3, '0') AS category_code,
                       LEFT(cat, 80) AS category_name,
                       0.15::REAL AS target_margin
                FROM (
                    SELECT DISTINCT COALESCE(NULLIF(TRIM(product_category_name), ''), 'uncategorized') AS cat
                    FROM olist_stg.products
                ) s;
            """)
            cur.execute("""
                INSERT INTO oltp.brands (brand_id, brand_name)
                SELECT ROW_NUMBER() OVER (ORDER BY st) AS brand_id,
                       'Olist-' || LEFT(st, 50) AS brand_name
                FROM (
                    SELECT DISTINCT COALESCE(NULLIF(TRIM(seller_state), ''), 'BR') AS st
                    FROM olist_stg.sellers
                ) s;
            """)
            cur.execute("""
                INSERT INTO oltp.stores (store_id, store_name, city, region, channel_type) VALUES
                (1, 'Olist Sudeste Hub (SP/RJ/MG)', 'Sao Paulo', 'Sudeste', 'Online'),
                (2, 'Olist Sul Hub (PR/SC/RS)', 'Curitiba', 'Sul', 'Online'),
                (3, 'Olist Regional Pickup & Outros', 'Brasilia', 'Centro-Oeste/Norte', 'Offline');
            """)
            cur.execute("""
                CREATE TEMP TABLE tmp_seller_map AS
                SELECT s.seller_id,
                       b.brand_id,
                       CASE
                           WHEN s.seller_state IN ('SP', 'RJ', 'MG', 'ES') THEN 1
                           WHEN s.seller_state IN ('PR', 'SC', 'RS') THEN 2
                           ELSE 3
                       END AS store_id
                FROM olist_stg.sellers s
                JOIN oltp.brands b ON b.brand_name = 'Olist-' || COALESCE(NULLIF(TRIM(s.seller_state), ''), 'BR');
            """)
            cur.execute("""
                CREATE TEMP TABLE tmp_prod_map AS
                WITH avg_p AS (
                    SELECT product_id,
                           GREATEST(0.01, ROUND(AVG(COALESCE(price, 0) + COALESCE(freight_value, 0))::NUMERIC, 2)) AS lp,
                           ROUND(AVG(COALESCE(freight_value, 0))::NUMERIC, 2) AS fc
                    FROM olist_stg.order_items
                    GROUP BY product_id
                ),
                prod_seller AS (
                    SELECT DISTINCT ON (oi.product_id) oi.product_id, sm.brand_id
                    FROM olist_stg.order_items oi
                    JOIN tmp_seller_map sm ON oi.seller_id = sm.seller_id
                    ORDER BY oi.product_id, oi.order_item_id
                ),
                def_brand AS (SELECT MIN(brand_id) AS bid FROM oltp.brands)
                SELECT ROW_NUMBER() OVER (ORDER BY p.product_id)::INT AS new_pid,
                       p.product_id AS olist_product_id,
                       'OL-' || LPAD(ROW_NUMBER() OVER (ORDER BY p.product_id)::TEXT, 6, '0') AS sku,
                       LEFT(COALESCE(NULLIF(TRIM(p.product_category_name), ''), 'uncategorized') || ' #' || LEFT(p.product_id, 8), 120) AS product_name,
                       c.category_id,
                       COALESCE(ps.brand_id, db.bid) AS brand_id,
                       COALESCE(ap.lp, 50.00)::NUMERIC(14,2) AS list_price,
                       COALESCE(ap.fc, 0.00)::NUMERIC(14,2) AS standard_cost
                FROM olist_stg.products p
                JOIN oltp.categories c ON c.category_name = LEFT(COALESCE(NULLIF(TRIM(p.product_category_name), ''), 'uncategorized'), 80)
                LEFT JOIN avg_p ap ON p.product_id = ap.product_id
                LEFT JOIN prod_seller ps ON p.product_id = ps.product_id
                CROSS JOIN def_brand db;

                INSERT INTO oltp.products (product_id, sku, product_name, category_id, brand_id, list_price, standard_cost)
                SELECT new_pid, sku, product_name, category_id, brand_id, list_price, standard_cost FROM tmp_prod_map;
            """)
            cur.execute("""
                CREATE TEMP TABLE tmp_cust_uniq AS
                SELECT customer_unique_id,
                       COUNT(*) AS cnt,
                       MIN(NULLIF(TRIM(customer_city), '')) AS city,
                       MIN(NULLIF(TRIM(customer_state), '')) AS region
                FROM olist_stg.customers
                GROUP BY customer_unique_id;

                CREATE TEMP TABLE tmp_cust_map AS
                SELECT ROW_NUMBER() OVER (ORDER BY customer_unique_id)::INT AS new_cid,
                       customer_unique_id,
                       'OLC-' || LPAD(ROW_NUMBER() OVER (ORDER BY customer_unique_id)::TEXT, 6, '0') AS customer_code,
                       CASE WHEN cnt >= 2 THEN 'Khách quay lại' ELSE 'Khách lẻ' END AS segment,
                       LEFT(COALESCE(city, 'Sao Paulo'), 50) AS city,
                       LEFT(COALESCE(region, 'SP'), 30) AS region
                FROM tmp_cust_uniq;

                CREATE TEMP TABLE tmp_cust_link AS
                SELECT c.customer_id AS olist_customer_id, cm.new_cid
                FROM olist_stg.customers c
                JOIN tmp_cust_map cm ON c.customer_unique_id = cm.customer_unique_id;

                CREATE TEMP TABLE tmp_cust_reg AS
                SELECT cl.new_cid,
                       COALESCE(MIN(o.order_purchase_timestamp)::DATE, DATE '2017-01-01') AS reg_date
                FROM tmp_cust_link cl
                LEFT JOIN olist_stg.orders o ON cl.olist_customer_id = o.customer_id
                GROUP BY cl.new_cid;

                INSERT INTO oltp.customers (customer_id, customer_code, segment, city, region, registered_date)
                SELECT cm.new_cid, cm.customer_code, cm.segment, cm.city, cm.region, cr.reg_date
                FROM tmp_cust_map cm
                JOIN tmp_cust_reg cr ON cm.new_cid = cr.new_cid;
            """)
            cur.execute("""
                CREATE TEMP TABLE tmp_ord_store AS
                SELECT DISTINCT ON (oi.order_id) oi.order_id, sm.store_id
                FROM olist_stg.order_items oi
                JOIN tmp_seller_map sm ON oi.seller_id = sm.seller_id
                ORDER BY oi.order_id, oi.order_item_id;

                CREATE TEMP TABLE tmp_ord_tot AS
                SELECT order_id,
                       SUM(GREATEST(0.01, ROUND((COALESCE(price, 0) + COALESCE(freight_value, 0))::NUMERIC, 2)))::NUMERIC(14,2) AS total_brl
                FROM olist_stg.order_items
                GROUP BY order_id;

                CREATE TEMP TABLE tmp_ord_map AS
                SELECT ROW_NUMBER() OVER (ORDER BY o.order_purchase_timestamp, o.order_id)::INT AS new_oid,
                       o.order_id AS olist_order_id,
                       'OL-' || LPAD(ROW_NUMBER() OVER (ORDER BY o.order_purchase_timestamp, o.order_id)::TEXT, 6, '0') AS order_code,
                       o.order_purchase_timestamp::DATE AS order_date,
                       cm.new_cid AS customer_id,
                       COALESCE(os.store_id, 1) AS store_id,
                       CASE
                           WHEN o.order_status = 'delivered' THEN 'Completed'
                           WHEN o.order_status IN ('canceled', 'unavailable') THEN 'Cancelled'
                           ELSE 'Returned'
                       END AS order_status,
                       COALESCE(ot.total_brl, 0)::NUMERIC(14,2) AS order_total
                FROM olist_stg.orders o
                JOIN tmp_cust_link cm ON o.customer_id = cm.olist_customer_id
                LEFT JOIN tmp_ord_store os ON o.order_id = os.order_id
                LEFT JOIN tmp_ord_tot ot ON o.order_id = ot.order_id;

                INSERT INTO oltp.orders (order_id, order_code, order_date, customer_id, store_id, order_status, order_total)
                SELECT new_oid, order_code, order_date, customer_id, store_id, order_status, order_total FROM tmp_ord_map;
            """)
            cur.execute("""
                INSERT INTO oltp.order_items (
                    order_item_id, order_id, product_id, quantity,
                    unit_price, unit_cost, discount_pct, line_revenue, line_cost
                )
                SELECT ROW_NUMBER() OVER (ORDER BY om.new_oid, oi.order_item_id)::INT AS new_iid,
                       om.new_oid,
                       pm.new_pid,
                       1 AS quantity,
                       GREATEST(0.01, ROUND((COALESCE(oi.price, 0) + COALESCE(oi.freight_value, 0))::NUMERIC, 2))::NUMERIC(14,2) AS unit_price,
                       ROUND(COALESCE(oi.freight_value, 0)::NUMERIC, 2)::NUMERIC(14,2) AS unit_cost,
                       0::REAL AS discount_pct,
                       GREATEST(0.01, ROUND((COALESCE(oi.price, 0) + COALESCE(oi.freight_value, 0))::NUMERIC, 2))::NUMERIC(14,2) AS line_revenue,
                       ROUND(COALESCE(oi.freight_value, 0)::NUMERIC, 2)::NUMERIC(14,2) AS line_cost
                FROM olist_stg.order_items oi
                JOIN tmp_ord_map om ON oi.order_id = om.olist_order_id
                JOIN tmp_prod_map pm ON oi.product_id = pm.olist_product_id;
            """)
            cur.execute("SELECT to_regclass('olist_stg.order_payments')")
            if cur.fetchone()[0]:
                cur.execute("""
                    INSERT INTO oltp.payments (payment_id, order_id, payment_method, payment_amount, payment_date)
                    SELECT ROW_NUMBER() OVER (ORDER BY om.new_oid, op.payment_sequential)::INT,
                           om.new_oid,
                           LEFT(COALESCE(NULLIF(TRIM(op.payment_type), ''), 'credit_card'), 40),
                           GREATEST(0, ROUND(COALESCE(op.payment_value, 0)::NUMERIC, 2))::NUMERIC(14,2),
                           om.order_date
                    FROM olist_stg.order_payments op
                    JOIN tmp_ord_map om ON op.order_id = om.olist_order_id;
                """)
            else:
                cur.execute("""
                    INSERT INTO oltp.payments (payment_id, order_id, payment_method, payment_amount, payment_date)
                    SELECT order_id, order_id, 'credit_card', order_total, order_date
                    FROM oltp.orders WHERE order_total > 0;
                """)
            for fn in ("03_etl_load_and_reconcile.sql", "06_powerbi_views.sql", "05_dq_experiments.sql", "07_webapp_tables.sql"):
                with open(os.path.join(root, "sql", fn), encoding="utf-8") as f:
                    cur.execute(f.read())
            cur.execute("""
                UPDATE app.inventory_stock SET qty_on_hand = 15 + (product_id % 40);
            """)
        conn.commit()
    print(f"ETL Olist done in {time.perf_counter() - t0:.2f}s")

if __name__ == "__main__":
    main()
