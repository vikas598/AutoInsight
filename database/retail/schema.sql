-- ============================================================
-- AutoInsight demo database: Retail (PostgreSQL 15+)
-- An Indian multi-category retailer with physical stores and an
-- online channel. Database name: autoinsight_retail
-- ============================================================

BEGIN;

-- ---------- stores ----------
CREATE TABLE IF NOT EXISTS stores (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120)    NOT NULL,
    city            VARCHAR(100)    NOT NULL,
    state           VARCHAR(100)    NOT NULL,
    store_type      VARCHAR(20)     NOT NULL
                        CHECK (store_type IN ('flagship','standard','outlet','online')),
    opened_on       DATE            NOT NULL,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- customers ----------
CREATE TABLE IF NOT EXISTS customers (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120)    NOT NULL,
    email           VARCHAR(255)    UNIQUE NOT NULL,
    phone           VARCHAR(15)     NOT NULL,
    city            VARCHAR(100)    NOT NULL,
    state           VARCHAR(100)    NOT NULL,
    signup_date     DATE            NOT NULL,
    loyalty_tier    VARCHAR(20)     NOT NULL DEFAULT 'none'
                        CHECK (loyalty_tier IN ('none','silver','gold','platinum')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- products ----------
CREATE TABLE IF NOT EXISTS products (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(20)     UNIQUE NOT NULL,
    name            VARCHAR(160)    NOT NULL,
    category        VARCHAR(30)     NOT NULL
                        CHECK (category IN ('electronics','apparel','home_kitchen',
                                            'beauty','groceries','sports','toys')),
    brand           VARCHAR(80)     NOT NULL,
    mrp             NUMERIC(12,2)   NOT NULL CHECK (mrp > 0),
    cost_price      NUMERIC(12,2)   NOT NULL CHECK (cost_price > 0),
    is_active       BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- inventory (stock per physical store) ----------
CREATE TABLE IF NOT EXISTS inventory (
    id                  SERIAL PRIMARY KEY,
    store_id            INTEGER     NOT NULL REFERENCES stores(id)   ON DELETE RESTRICT,
    product_id          INTEGER     NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity_on_hand    INTEGER     NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
    reorder_level       INTEGER     NOT NULL DEFAULT 5 CHECK (reorder_level >= 0),
    last_restocked_on   DATE,
    created_at          TIMESTAMP   NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP   NOT NULL DEFAULT NOW(),
    UNIQUE (store_id, product_id)
);

-- ---------- orders ----------
CREATE TABLE IF NOT EXISTS orders (
    id              SERIAL PRIMARY KEY,
    customer_id     INTEGER         NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    store_id        INTEGER         NOT NULL REFERENCES stores(id)    ON DELETE RESTRICT,
    order_date      DATE            NOT NULL,
    channel         VARCHAR(20)     NOT NULL CHECK (channel IN ('online','in_store')),
    payment_method  VARCHAR(20)     NOT NULL
                        CHECK (payment_method IN ('upi','card','cash','cod','emi','wallet')),
    status          VARCHAR(20)     NOT NULL DEFAULT 'placed'
                        CHECK (status IN ('placed','shipped','delivered','cancelled','returned')),
    items_count     INTEGER         NOT NULL CHECK (items_count > 0),
    gross_amount    NUMERIC(12,2)   NOT NULL CHECK (gross_amount >= 0),
    discount_amount NUMERIC(12,2)   NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    total_amount    NUMERIC(12,2)   NOT NULL CHECK (total_amount >= 0),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- order_items ----------
CREATE TABLE IF NOT EXISTS order_items (
    id              SERIAL PRIMARY KEY,
    order_id        INTEGER         NOT NULL REFERENCES orders(id)   ON DELETE RESTRICT,
    product_id      INTEGER         NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity        INTEGER         NOT NULL CHECK (quantity > 0),
    unit_price      NUMERIC(12,2)   NOT NULL CHECK (unit_price >= 0),
    line_total      NUMERIC(12,2)   NOT NULL CHECK (line_total >= 0),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- returns ----------
CREATE TABLE IF NOT EXISTS returns (
    id              SERIAL PRIMARY KEY,
    order_id        INTEGER         NOT NULL REFERENCES orders(id)   ON DELETE RESTRICT,
    product_id      INTEGER         NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    return_date     DATE            NOT NULL,
    reason          VARCHAR(30)     NOT NULL
                        CHECK (reason IN ('damaged','wrong_item','size_issue',
                                          'not_as_described','changed_mind')),
    refund_amount   NUMERIC(12,2)   NOT NULL CHECK (refund_amount >= 0),
    status          VARCHAR(20)     NOT NULL DEFAULT 'requested'
                        CHECK (status IN ('requested','approved','rejected','refunded')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- indexes ----------
CREATE INDEX IF NOT EXISTS idx_orders_date        ON orders (order_date);
CREATE INDEX IF NOT EXISTS idx_orders_customer    ON orders (customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_store       ON orders (store_id);
CREATE INDEX IF NOT EXISTS idx_order_items_order  ON order_items (order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_prod   ON order_items (product_id);
CREATE INDEX IF NOT EXISTS idx_returns_order      ON returns (order_id);
CREATE INDEX IF NOT EXISTS idx_products_category  ON products (category);

-- ---------- updated_at trigger ----------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['stores','customers','products','inventory','orders','returns']
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()', tbl, tbl);
    END LOOP;
END;
$$;

COMMIT;
