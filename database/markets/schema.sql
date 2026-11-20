-- ============================================================
-- AutoInsight demo database: Indian markets (PostgreSQL 15+)
-- SYNTHETIC historical data for education/demo: fictional NSE-style
-- companies across real sectors, a synthetic equal-weight index, and
-- gold & silver in INR. Not real market data. Not investment advice.
-- Database name: autoinsight_markets
-- ============================================================

BEGIN;

-- ---------- instruments ----------
CREATE TABLE IF NOT EXISTS instruments (
    id              SERIAL PRIMARY KEY,
    symbol          VARCHAR(20)     UNIQUE NOT NULL,
    name            VARCHAR(120)    NOT NULL,
    asset_class     VARCHAR(20)     NOT NULL CHECK (asset_class IN ('equity','index','commodity')),
    sector          VARCHAR(60),                          -- NULL for the index and commodities
    exchange        VARCHAR(10)     NOT NULL CHECK (exchange IN ('NSE','MCX','INDEX')),
    price_unit      VARCHAR(20)     NOT NULL,             -- 'per share', 'points', 'per 10 g', 'per kg'
    is_active       BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- daily_prices (one row per instrument per trading day, INR) ----------
CREATE TABLE IF NOT EXISTS daily_prices (
    id              SERIAL PRIMARY KEY,
    instrument_id   INTEGER         NOT NULL REFERENCES instruments(id) ON DELETE RESTRICT,
    trade_date      DATE            NOT NULL,
    open            NUMERIC(14,2)   NOT NULL CHECK (open  > 0),
    high            NUMERIC(14,2)   NOT NULL CHECK (high  > 0),
    low             NUMERIC(14,2)   NOT NULL CHECK (low   > 0),
    close           NUMERIC(14,2)   NOT NULL CHECK (close > 0),
    volume          BIGINT                   CHECK (volume >= 0),   -- NULL for the index
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    UNIQUE (instrument_id, trade_date),
    CHECK (high >= low)
);

-- ---------- dividends ----------
CREATE TABLE IF NOT EXISTS dividends (
    id                  SERIAL PRIMARY KEY,
    instrument_id       INTEGER         NOT NULL REFERENCES instruments(id) ON DELETE RESTRICT,
    ex_date             DATE            NOT NULL,
    amount_per_share    NUMERIC(10,2)   NOT NULL CHECK (amount_per_share > 0),
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- investors ----------
CREATE TABLE IF NOT EXISTS investors (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120)    NOT NULL,
    email           VARCHAR(255)    UNIQUE NOT NULL,
    phone           VARCHAR(15)     NOT NULL,
    city            VARCHAR(100)    NOT NULL,
    state           VARCHAR(100)    NOT NULL,
    risk_profile    VARCHAR(20)     NOT NULL
                        CHECK (risk_profile IN ('conservative','moderate','aggressive')),
    joined_on       DATE            NOT NULL,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- trades ----------
CREATE TABLE IF NOT EXISTS trades (
    id              SERIAL PRIMARY KEY,
    investor_id     INTEGER         NOT NULL REFERENCES investors(id)   ON DELETE RESTRICT,
    instrument_id   INTEGER         NOT NULL REFERENCES instruments(id) ON DELETE RESTRICT,
    trade_date      DATE            NOT NULL,
    side            VARCHAR(4)      NOT NULL CHECK (side IN ('buy','sell')),
    quantity        INTEGER         NOT NULL CHECK (quantity > 0),
    price           NUMERIC(14,2)   NOT NULL CHECK (price > 0),
    brokerage       NUMERIC(12,2)   NOT NULL DEFAULT 0 CHECK (brokerage >= 0),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- daily_returns (view): day-on-day % change per instrument ----------
CREATE OR REPLACE VIEW daily_returns AS
SELECT
    p.instrument_id,
    i.symbol,
    p.trade_date,
    p.close,
    LAG(p.close) OVER w                                            AS prev_close,
    ROUND((p.close / NULLIF(LAG(p.close) OVER w, 0) - 1) * 100, 4) AS daily_return_pct,
    p.volume
FROM daily_prices p
JOIN instruments i ON i.id = p.instrument_id
WINDOW w AS (PARTITION BY p.instrument_id ORDER BY p.trade_date);

-- ---------- indexes ----------
CREATE INDEX IF NOT EXISTS idx_prices_date        ON daily_prices (trade_date);
CREATE INDEX IF NOT EXISTS idx_trades_investor    ON trades (investor_id);
CREATE INDEX IF NOT EXISTS idx_trades_instrument  ON trades (instrument_id);
CREATE INDEX IF NOT EXISTS idx_trades_date        ON trades (trade_date);
CREATE INDEX IF NOT EXISTS idx_dividends_instr    ON dividends (instrument_id);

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
    FOREACH tbl IN ARRAY ARRAY['instruments','investors','trades']
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()', tbl, tbl);
    END LOOP;
END;
$$;

COMMIT;
