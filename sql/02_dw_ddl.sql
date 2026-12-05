CREATE SCHEMA IF NOT EXISTS stg;
CREATE SCHEMA IF NOT EXISTS dw;

DROP TABLE IF EXISTS dw.fact_sales CASCADE;
DROP TABLE IF EXISTS dw.dim_date CASCADE;
DROP TABLE IF EXISTS dw.dim_product CASCADE;
DROP TABLE IF EXISTS dw.dim_customer CASCADE;
DROP TABLE IF EXISTS dw.dim_store CASCADE;
DROP TABLE IF EXISTS stg.dq_rejects CASCADE;

CREATE TABLE dw.dim_date (
    date_key    INTEGER PRIMARY KEY,
    full_date   DATE NOT NULL UNIQUE,
    year        SMALLINT NOT NULL,
    quarter     SMALLINT NOT NULL,
    month       SMALLINT NOT NULL,
    month_label VARCHAR(7) NOT NULL
);

CREATE TABLE dw.dim_product (
    product_key   INTEGER PRIMARY KEY,
    product_id    INTEGER NOT NULL UNIQUE,
    sku           VARCHAR(30) NOT NULL UNIQUE,
    product_name  VARCHAR(120) NOT NULL,
    category_code VARCHAR(20) NOT NULL,
    category_name VARCHAR(80) NOT NULL,
    brand_name    VARCHAR(60) NOT NULL,
    list_price    NUMERIC(14,2) NOT NULL,
    standard_cost NUMERIC(14,2) NOT NULL
);

CREATE TABLE dw.dim_customer (
    customer_key    INTEGER PRIMARY KEY,
    customer_code   VARCHAR(20) NOT NULL UNIQUE,
    segment         VARCHAR(40) NOT NULL,
    city            VARCHAR(50) NOT NULL,
    region          VARCHAR(30) NOT NULL,
    registered_date DATE NOT NULL
);

CREATE TABLE dw.dim_store (
    store_key    INTEGER PRIMARY KEY,
    store_name   VARCHAR(80) NOT NULL,
    city         VARCHAR(50) NOT NULL,
    region       VARCHAR(30) NOT NULL,
    channel_type VARCHAR(20) NOT NULL
);

CREATE TABLE dw.fact_sales (
    sales_key     BIGSERIAL PRIMARY KEY,
    order_item_id INTEGER NOT NULL UNIQUE,
    order_id      INTEGER NOT NULL,
    date_key      INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    product_key   INTEGER NOT NULL REFERENCES dw.dim_product(product_key),
    customer_key  INTEGER NOT NULL REFERENCES dw.dim_customer(customer_key),
    store_key     INTEGER NOT NULL REFERENCES dw.dim_store(store_key),
    order_status  VARCHAR(20) NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    gross_revenue NUMERIC(14,2)  NOT NULL CHECK (gross_revenue >= 0),
    cost_of_goods NUMERIC(14,2)  NOT NULL CHECK (cost_of_goods >= 0),
    gross_profit  NUMERIC(14,2)  NOT NULL
);

CREATE TABLE stg.dq_rejects (
    reject_id     BIGSERIAL PRIMARY KEY,
    rejected_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_table  VARCHAR(60) NOT NULL,
    record_key    VARCHAR(60),
    error_code    VARCHAR(20) NOT NULL,
    error_reason  TEXT NOT NULL,
    raw_payload   JSONB
);

CREATE INDEX idx_fact_status_date ON dw.fact_sales (order_status, date_key);
CREATE INDEX idx_fact_product     ON dw.fact_sales (product_key);
CREATE INDEX idx_fact_customer    ON dw.fact_sales (customer_key);
CREATE INDEX idx_fact_store       ON dw.fact_sales (store_key);
CREATE INDEX idx_dim_date_ym      ON dw.dim_date (year, month, date_key);
