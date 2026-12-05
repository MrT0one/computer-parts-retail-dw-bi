#!/usr/bin/env python3
import argparse
import csv
import datetime as dt
import os
import sqlite3
import statistics
import time


def load_csv_rows(path: str):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_sqlite_db(data_dir: str, db_path: str):
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE oltp_categories (
        category_id INTEGER PRIMARY KEY, category_code TEXT, category_name TEXT, target_margin REAL
    );
    CREATE TABLE oltp_brands (brand_id INTEGER PRIMARY KEY, brand_name TEXT);
    CREATE TABLE oltp_stores (
        store_id INTEGER PRIMARY KEY, store_name TEXT, city TEXT, region TEXT, channel_type TEXT
    );
    CREATE TABLE oltp_products (
        product_id INTEGER PRIMARY KEY, sku TEXT, product_name TEXT,
        category_id INTEGER, brand_id INTEGER, list_price INTEGER, standard_cost INTEGER
    );
    CREATE TABLE oltp_customers (
        customer_id INTEGER PRIMARY KEY, customer_code TEXT, segment TEXT,
        city TEXT, region TEXT, registered_date TEXT
    );
    CREATE TABLE oltp_orders (
        order_id INTEGER PRIMARY KEY, order_code TEXT, order_date TEXT,
        customer_id INTEGER, store_id INTEGER, order_status TEXT, order_total INTEGER
    );
    CREATE TABLE oltp_order_items (
        order_item_id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER,
        quantity INTEGER, unit_price INTEGER, unit_cost INTEGER,
        discount_pct REAL, line_revenue INTEGER, line_cost INTEGER
    );
    CREATE TABLE oltp_payments (
        payment_id INTEGER PRIMARY KEY, order_id INTEGER, payment_method TEXT,
        payment_amount INTEGER, payment_date TEXT
    );

    CREATE INDEX idx_oltp_orders_date ON oltp_orders(order_date);
    CREATE INDEX idx_oltp_orders_cust ON oltp_orders(customer_id);
    CREATE INDEX idx_oltp_items_order ON oltp_order_items(order_id);
    CREATE INDEX idx_oltp_items_prod  ON oltp_order_items(product_id);
    CREATE INDEX idx_oltp_pay_order   ON oltp_payments(order_id);
    """)

    specs = [
        ("oltp_categories", ["category_id", "category_code", "category_name", "target_margin"]),
        ("oltp_brands", ["brand_id", "brand_name"]),
        ("oltp_stores", ["store_id", "store_name", "city", "region", "channel_type"]),
        ("oltp_products", ["product_id", "sku", "product_name", "category_id", "brand_id", "list_price", "standard_cost"]),
        ("oltp_customers", ["customer_id", "customer_code", "segment", "city", "region", "registered_date"]),
        ("oltp_orders", ["order_id", "order_code", "order_date", "customer_id", "store_id", "order_status", "order_total"]),
        ("oltp_order_items", ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "unit_cost", "discount_pct", "line_revenue", "line_cost"]),
        ("oltp_payments", ["payment_id", "order_id", "payment_method", "payment_amount", "payment_date"]),
    ]

    for tbl, cols in specs:
        rows = load_csv_rows(os.path.join(data_dir, f"{tbl}.csv"))
        placeholders = ",".join("?" for _ in cols)
        cur.executemany(
            f"INSERT INTO {tbl} ({','.join(cols)}) VALUES ({placeholders})",
            [[r[c] for c in cols] for r in rows],
        )

    t0 = time.perf_counter()
    cur.executescript("""
    CREATE TABLE dim_date (
        date_key INTEGER PRIMARY KEY, full_date TEXT, year INTEGER,
        quarter INTEGER, month INTEGER, month_label TEXT
    );
    CREATE TABLE dim_product (
        product_key INTEGER PRIMARY KEY, product_id INTEGER UNIQUE, sku TEXT,
        product_name TEXT, category_code TEXT, category_name TEXT,
        brand_name TEXT, list_price INTEGER, standard_cost INTEGER
    );
    CREATE TABLE dim_customer (
        customer_key INTEGER PRIMARY KEY, customer_code TEXT, segment TEXT,
        city TEXT, region TEXT, registered_date TEXT
    );
    CREATE TABLE dim_store (
        store_key INTEGER PRIMARY KEY, store_name TEXT, city TEXT, region TEXT, channel_type TEXT
    );
    CREATE TABLE fact_sales (
        sales_key INTEGER PRIMARY KEY AUTOINCREMENT,
        order_item_id INTEGER UNIQUE, order_id INTEGER,
        date_key INTEGER, product_key INTEGER, customer_key INTEGER, store_key INTEGER,
        order_status TEXT, quantity INTEGER, gross_revenue INTEGER,
        cost_of_goods INTEGER, gross_profit INTEGER
    );
    """)

    d = dt.date(2024, 1, 1)
    dates = []
    while d <= dt.date(2025, 12, 31):
        dates.append((int(d.strftime("%Y%m%d")), d.isoformat(), d.year, (d.month - 1) // 3 + 1, d.month, d.strftime("%Y-%m")))
        d += dt.timedelta(days=1)
    cur.executemany("INSERT INTO dim_date VALUES (?,?,?,?,?,?)", dates)

    cur.executescript("""
    INSERT INTO dim_product
    SELECT p.product_id, p.product_id, p.sku, p.product_name,
           c.category_code, c.category_name, b.brand_name, p.list_price, p.standard_cost
    FROM oltp_products p
    JOIN oltp_categories c ON p.category_id = c.category_id
    JOIN oltp_brands b     ON p.brand_id = b.brand_id;

    INSERT INTO dim_customer SELECT * FROM oltp_customers;
    INSERT INTO dim_store    SELECT * FROM oltp_stores;

    INSERT OR IGNORE INTO fact_sales (
        order_item_id, order_id, date_key, product_key, customer_key, store_key,
        order_status, quantity, gross_revenue, cost_of_goods, gross_profit
    )
    SELECT oi.order_item_id, o.order_id,
           CAST(REPLACE(o.order_date, '-', '') AS INTEGER),
           dp.product_key, o.customer_id, o.store_id, o.order_status,
           oi.quantity, oi.line_revenue, oi.line_cost, (oi.line_revenue - oi.line_cost)
    FROM oltp_order_items oi
    JOIN oltp_orders o ON oi.order_id = o.order_id
    JOIN dim_product dp ON oi.product_id = dp.product_id
    WHERE oi.quantity > 0 AND oi.line_revenue IS NOT NULL
      AND oi.unit_price BETWEEN 100000 AND 100000000;

    CREATE INDEX idx_fact_status_date ON fact_sales(order_status, date_key);
    CREATE INDEX idx_fact_product     ON fact_sales(product_key);
    CREATE INDEX idx_fact_customer    ON fact_sales(customer_key);
    CREATE INDEX idx_fact_store       ON fact_sales(store_key);
    CREATE INDEX idx_dim_date_ym      ON dim_date(year, month, date_key);
    ANALYZE;
    """)
    conn.commit()
    etl_ms = (time.perf_counter() - t0) * 1000.0
    print(f"ETL & Indexing completed in {etl_ms:.1f} ms")
    return conn


def run_reconciliation(conn):
    cur = conn.cursor()
    oltp = cur.execute("""
        SELECT COUNT(DISTINCT o.order_id), COUNT(oi.order_item_id),
               COUNT(DISTINCT CASE WHEN o.order_status='Completed' THEN o.order_id END),
               SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue ELSE 0 END),
               SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END)
        FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
    """).fetchone()
    star = cur.execute("""
        SELECT COUNT(DISTINCT order_id), COUNT(order_item_id),
               COUNT(DISTINCT CASE WHEN order_status='Completed' THEN order_id END),
               SUM(CASE WHEN order_status='Completed' THEN gross_revenue ELSE 0 END),
               SUM(CASE WHEN order_status='Completed' THEN gross_profit ELSE 0 END)
        FROM fact_sales
    """).fetchone()
    trap = cur.execute("""
        SELECT SUM(oi.line_revenue)
        FROM oltp_orders o
        JOIN oltp_order_items oi ON o.order_id = oi.order_id
        JOIN oltp_payments p ON o.order_id = p.order_id
        WHERE o.order_status = 'Completed'
    """).fetchone()[0]

    assert oltp == star, f"Reconciliation mismatch: OLTP={oltp}, STAR={star}"
    print("\nReconciliation (OLTP vs Star):")
    print(f"All orders       : {star[0]:,} (Match 100%)")
    print(f"Order items      : {star[1]:,} (Match 100%)")
    print(f"Completed orders : {star[2]:,} (Match 100%)")
    print(f"Net Revenue      : {star[3]:,} VND (Match 100%)")
    print(f"Gross Profit     : {star[4]:,} VND (Match 100%)")
    print(f"Payment JOIN trap: {trap:,} VND (+{(trap/star[3]-1)*100:.2f}%)")


def run_benchmarks(conn, runs=15):
    queries = [
        (
            "Q1",
            """SELECT SUBSTR(o.order_date, 1, 7) AS m, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
               WHERE o.order_status = 'Completed' GROUP BY m ORDER BY m""",
            """SELECT d.month_label AS m, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM fact_sales f JOIN dim_date d ON f.date_key = d.date_key
               WHERE f.order_status = 'Completed' GROUP BY d.month_label ORDER BY m""",
        ),
        (
            "Q2",
            """SELECT c.category_name, SUM(oi.quantity), SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
               JOIN oltp_products p ON oi.product_id = p.product_id
               JOIN oltp_categories c ON p.category_id = c.category_id
               WHERE o.order_status = 'Completed' GROUP BY c.category_name ORDER BY 3 DESC""",
            """SELECT dp.category_name, SUM(f.quantity), SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM fact_sales f JOIN dim_product dp ON f.product_key = dp.product_key
               WHERE f.order_status = 'Completed' GROUP BY dp.category_name ORDER BY 3 DESC""",
        ),
        (
            "Q3",
            """SELECT b.brand_name, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue)
               FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
               JOIN oltp_products p ON oi.product_id = p.product_id
               JOIN oltp_brands b ON p.brand_id = b.brand_id
               WHERE o.order_status = 'Completed' AND o.order_date >= '2025-01-01'
               GROUP BY b.brand_name ORDER BY 3 DESC LIMIT 10""",
            """SELECT dp.brand_name, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue)
               FROM fact_sales f JOIN dim_product dp ON f.product_key = dp.product_key
               JOIN dim_date d ON f.date_key = d.date_key
               WHERE f.order_status = 'Completed' AND d.year >= 2025
               GROUP BY dp.brand_name ORDER BY 3 DESC LIMIT 10""",
        ),
        (
            "Q4",
            """SELECT s.store_name, cu.segment, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue)
               FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
               JOIN oltp_stores s ON o.store_id = s.store_id
               JOIN oltp_customers cu ON o.customer_id = cu.customer_id
               WHERE o.order_status = 'Completed' GROUP BY s.store_name, cu.segment ORDER BY 1, 4 DESC""",
            """SELECT ds.store_name, dc.segment, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue)
               FROM fact_sales f JOIN dim_store ds ON f.store_key = ds.store_key
               JOIN dim_customer dc ON f.customer_key = dc.customer_key
               WHERE f.order_status = 'Completed' GROUP BY ds.store_name, dc.segment ORDER BY 1, 4 DESC""",
        ),
        (
            "Q5",
            """SELECT CAST(SUBSTR(o.order_date, 1, 4) AS INT) AS yr,
                      ((CAST(SUBSTR(o.order_date, 6, 2) AS INT) - 1) / 3) + 1 AS qtr,
                      c.category_code, s.channel_type, SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp_orders o JOIN oltp_order_items oi ON o.order_id = oi.order_id
               JOIN oltp_products p ON oi.product_id = p.product_id
               JOIN oltp_categories c ON p.category_id = c.category_id
               JOIN oltp_stores s ON o.store_id = s.store_id
               WHERE o.order_status = 'Completed' GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""",
            """SELECT d.year, d.quarter, dp.category_code, ds.channel_type, SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM fact_sales f JOIN dim_date d ON f.date_key = d.date_key
               JOIN dim_product dp ON f.product_key = dp.product_key
               JOIN dim_store ds ON f.store_key = ds.store_key
               WHERE f.order_status = 'Completed' GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""",
        ),
    ]

    print(f"\nBenchmark Q1-Q5 ({runs} runs, median ms):")
    cur = conn.cursor()
    for code, q_oltp, q_star in queries:
        r_oltp = cur.execute(q_oltp).fetchall()
        r_star = cur.execute(q_star).fetchall()
        assert r_oltp == r_star, f"{code} result mismatch!"

        t_oltp, t_star = [], []
        for _ in range(runs):
            s = time.perf_counter()
            cur.execute(q_oltp).fetchall()
            t_oltp.append((time.perf_counter() - s) * 1000.0)
            s = time.perf_counter()
            cur.execute(q_star).fetchall()
            t_star.append((time.perf_counter() - s) * 1000.0)
        m0 = statistics.median(t_oltp)
        m1 = statistics.median(t_star)
        print(f"  {code}: OLTP B0 = {m0:6.2f} ms | Star M1 = {m1:6.2f} ms | Speedup = {m0/m1:.2f}x | Rows match: {len(r_star)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw"))
    parser.add_argument("--db-path", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "retail_dw_verify.sqlite"))
    args = parser.parse_args()

    conn = build_sqlite_db(args.data_dir, args.db_path)
    run_reconciliation(conn)
    run_benchmarks(conn)
    conn.close()


if __name__ == "__main__":
    main()
