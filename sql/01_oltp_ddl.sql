CREATE SCHEMA IF NOT EXISTS oltp;

DROP TABLE IF EXISTS oltp.payments CASCADE;
DROP TABLE IF EXISTS oltp.order_items CASCADE;
DROP TABLE IF EXISTS oltp.orders CASCADE;
DROP TABLE IF EXISTS oltp.products CASCADE;
DROP TABLE IF EXISTS oltp.customers CASCADE;
DROP TABLE IF EXISTS oltp.stores CASCADE;
DROP TABLE IF EXISTS oltp.brands CASCADE;
DROP TABLE IF EXISTS oltp.categories CASCADE;

CREATE TABLE oltp.categories (
    category_id   INTEGER PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL UNIQUE,
    category_name VARCHAR(80) NOT NULL,
    target_margin REAL NOT NULL
);

CREATE TABLE oltp.brands (
    brand_id   INTEGER PRIMARY KEY,
    brand_name VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE oltp.stores (
    store_id     INTEGER PRIMARY KEY,
    store_name   VARCHAR(80) NOT NULL,
    city         VARCHAR(50) NOT NULL,
    region       VARCHAR(30) NOT NULL,
    channel_type VARCHAR(20) NOT NULL CHECK (channel_type IN ('Offline', 'Online'))
);

CREATE TABLE oltp.products (
    product_id    INTEGER PRIMARY KEY,
    sku           VARCHAR(30) NOT NULL UNIQUE,
    product_name  VARCHAR(120) NOT NULL,
    category_id   INTEGER NOT NULL REFERENCES oltp.categories(category_id),
    brand_id      INTEGER NOT NULL REFERENCES oltp.brands(brand_id),
    list_price    NUMERIC(14,2) NOT NULL CHECK (list_price > 0),
    standard_cost NUMERIC(14,2) NOT NULL CHECK (standard_cost >= 0)
);

CREATE TABLE oltp.customers (
    customer_id     INTEGER PRIMARY KEY,
    customer_code   VARCHAR(20) NOT NULL UNIQUE,
    segment         VARCHAR(40) NOT NULL,
    city            VARCHAR(50) NOT NULL,
    region          VARCHAR(30) NOT NULL,
    registered_date DATE NOT NULL
);

CREATE TABLE oltp.orders (
    order_id     INTEGER PRIMARY KEY,
    order_code   VARCHAR(20) NOT NULL UNIQUE,
    order_date   DATE NOT NULL,
    customer_id  INTEGER NOT NULL REFERENCES oltp.customers(customer_id),
    store_id     INTEGER NOT NULL REFERENCES oltp.stores(store_id),
    order_status VARCHAR(20) NOT NULL CHECK (order_status IN ('Completed', 'Cancelled', 'Returned')),
    order_total  NUMERIC(14,2) NOT NULL CHECK (order_total >= 0)
);

CREATE TABLE oltp.order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      INTEGER NOT NULL REFERENCES oltp.orders(order_id),
    product_id    INTEGER NOT NULL REFERENCES oltp.products(product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(14,2) NOT NULL CHECK (unit_price > 0),
    unit_cost     NUMERIC(14,2) NOT NULL CHECK (unit_cost >= 0),
    discount_pct  REAL NOT NULL DEFAULT 0,
    line_revenue  NUMERIC(14,2) NOT NULL CHECK (line_revenue >= 0),
    line_cost     NUMERIC(14,2) NOT NULL CHECK (line_cost >= 0)
);

CREATE TABLE oltp.payments (
    payment_id     INTEGER PRIMARY KEY,
    order_id       INTEGER NOT NULL REFERENCES oltp.orders(order_id),
    payment_method VARCHAR(40) NOT NULL,
    payment_amount NUMERIC(14,2) NOT NULL CHECK (payment_amount >= 0),
    payment_date   DATE NOT NULL
);

CREATE INDEX idx_oltp_orders_date     ON oltp.orders (order_date);
CREATE INDEX idx_oltp_orders_customer ON oltp.orders (customer_id);
CREATE INDEX idx_oltp_items_order     ON oltp.order_items (order_id);
CREATE INDEX idx_oltp_items_product   ON oltp.order_items (product_id);
CREATE INDEX idx_oltp_payments_order  ON oltp.payments (order_id);
