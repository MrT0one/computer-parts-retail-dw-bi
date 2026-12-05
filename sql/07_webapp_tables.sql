CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.users (
    user_id       SERIAL PRIMARY KEY,
    username      VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name     VARCHAR(100) NOT NULL,
    role          VARCHAR(20) NOT NULL CHECK (role IN ('admin', 'staff')),
    store_id      INTEGER REFERENCES oltp.stores(store_id),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app.inventory_stock (
    product_id   INTEGER PRIMARY KEY REFERENCES oltp.products(product_id),
    qty_on_hand  INTEGER NOT NULL DEFAULT 0 CHECK (qty_on_hand >= 0),
    min_stock    INTEGER NOT NULL DEFAULT 5,
    updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app.stock_movements (
    movement_id   BIGSERIAL PRIMARY KEY,
    product_id    INTEGER NOT NULL REFERENCES oltp.products(product_id),
    store_id      INTEGER NOT NULL REFERENCES oltp.stores(store_id),
    movement_type VARCHAR(10) NOT NULL CHECK (movement_type IN ('IN', 'OUT')),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    note          TEXT,
    created_by    VARCHAR(50) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app.cash_transactions (
    tx_id          BIGSERIAL PRIMARY KEY,
    store_id       INTEGER NOT NULL REFERENCES oltp.stores(store_id),
    tx_type        VARCHAR(10) NOT NULL CHECK (tx_type IN ('IN', 'OUT')),
    payment_method VARCHAR(40) NOT NULL DEFAULT 'Tiền mặt',
    amount_vnd     NUMERIC(14,2) NOT NULL CHECK (amount_vnd > 0),
    description    TEXT,
    created_by     VARCHAR(50) NOT NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app.suppliers (
    supplier_id   SERIAL PRIMARY KEY,
    supplier_code VARCHAR(20) NOT NULL UNIQUE,
    supplier_name VARCHAR(120) NOT NULL,
    contact_phone VARCHAR(30),
    main_brands   VARCHAR(160),
    city          VARCHAR(60)
);

CREATE TABLE IF NOT EXISTS app.warranty_tickets (
    ticket_id      SERIAL PRIMARY KEY,
    ticket_code    VARCHAR(20) NOT NULL UNIQUE,
    order_code     VARCHAR(20),
    customer_code  VARCHAR(20),
    product_id     INTEGER REFERENCES oltp.products(product_id),
    serial_number  VARCHAR(60),
    issue_desc     TEXT NOT NULL,
    status         VARCHAR(30) NOT NULL DEFAULT 'Tiếp nhận'
                   CHECK (status IN ('Tiếp nhận', 'Đang kiểm tra', 'Gửi hãng', 'Đổi mới', 'Đã trả khách')),
    created_by     VARCHAR(50) NOT NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app.settings (
    setting_key   VARCHAR(60) PRIMARY KEY,
    setting_value TEXT
);

INSERT INTO app.inventory_stock (product_id, qty_on_hand, min_stock)
SELECT p.product_id, 12 + ((p.product_id * 7) % 35), 5
FROM oltp.products p
ON CONFLICT (product_id) DO NOTHING;


ALTER TABLE app.stock_movements ALTER COLUMN unit_price TYPE NUMERIC(14,2);
ALTER TABLE app.cash_transactions ALTER COLUMN amount_vnd TYPE NUMERIC(14,2);
