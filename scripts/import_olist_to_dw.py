#!/usr/bin/env python3
import os
import psycopg2

PG_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "port": int(os.environ.get("PGPORT", "5432")),
    "dbname": os.environ.get("PGDATABASE", "retail_dw"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", "123"),
}


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    olist_dir = os.path.join(root, "data", "olist")
    files = [
        ("orders", "olist_orders_dataset.csv"),
        ("order_items", "olist_order_items_dataset.csv"),
        ("products", "olist_products_dataset.csv"),
        ("customers", "olist_customers_dataset.csv"),
        ("sellers", "olist_sellers_dataset.csv"),
        ("order_payments", "olist_order_payments_dataset.csv"),
    ]
    missing = [fn for _, fn in files if not os.path.exists(os.path.join(olist_dir, fn))]
    if missing:
        print("Missing Olist CSV files in data/olist/:", ", ".join(missing))
        return

    with psycopg2.connect(**PG_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS olist_stg;")
            cur.execute("""
                DROP TABLE IF EXISTS olist_stg.orders, olist_stg.order_items, olist_stg.products,
                    olist_stg.customers, olist_stg.sellers, olist_stg.order_payments;
                CREATE TABLE olist_stg.orders (
                    order_id TEXT, customer_id TEXT, order_status TEXT,
                    order_purchase_timestamp TIMESTAMP, order_approved_at TEXT,
                    order_delivered_carrier_date TEXT, order_delivered_customer_date TEXT,
                    order_estimated_delivery_date TEXT
                );
                CREATE TABLE olist_stg.order_items (
                    order_id TEXT, order_item_id INT, product_id TEXT, seller_id TEXT,
                    shipping_limit_date TEXT, price NUMERIC, freight_value NUMERIC
                );
                CREATE TABLE olist_stg.products (
                    product_id TEXT, product_category_name TEXT, product_name_lenght INT,
                    product_description_lenght INT, product_photos_qty INT,
                    product_weight_g INT, product_length_cm INT, product_height_cm INT, product_width_cm INT
                );
                CREATE TABLE olist_stg.customers (
                    customer_id TEXT, customer_unique_id TEXT, customer_zip_code_prefix TEXT,
                    customer_city TEXT, customer_state TEXT
                );
                CREATE TABLE olist_stg.sellers (
                    seller_id TEXT, seller_zip_code_prefix TEXT, seller_city TEXT, seller_state TEXT
                );
                CREATE TABLE olist_stg.order_payments (
                    order_id TEXT, payment_sequential INT, payment_type TEXT,
                    payment_installments INT, payment_value NUMERIC
                );
            """)
            for tbl, fname in files:
                with open(os.path.join(olist_dir, fname), encoding="utf-8") as fh:
                    cur.copy_expert(f"COPY olist_stg.{tbl} FROM STDIN WITH (FORMAT csv, HEADER true)", fh)
            conn.commit()
            print("Loaded 6 Olist tables into olist_stg.")


if __name__ == "__main__":
    main()
