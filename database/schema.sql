-- ============================================================
-- AutoInsight Dealership Schema  (PostgreSQL 15+)
-- Step 1 of Phase 1 Build Plan
-- ============================================================

BEGIN;

-- ---------- salespersons ----------
CREATE TABLE IF NOT EXISTS salespersons (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120)    NOT NULL,
    email           VARCHAR(255)    UNIQUE NOT NULL,
    phone           VARCHAR(15),
    hire_date       DATE            NOT NULL,
    department      VARCHAR(60)     NOT NULL
                        CHECK (department IN ('new_cars','used_cars','service','finance')),
    commission_rate NUMERIC(4,2)    NOT NULL DEFAULT 2.00
                        CHECK (commission_rate BETWEEN 0 AND 15),
    is_active       BOOLEAN         NOT NULL DEFAULT TRUE,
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
    state           VARCHAR(100)    NOT NULL DEFAULT 'Delhi',
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- vehicles ----------
CREATE TABLE IF NOT EXISTS vehicles (
    id              SERIAL PRIMARY KEY,
    make            VARCHAR(60)     NOT NULL,
    model           VARCHAR(80)     NOT NULL,
    year            SMALLINT        NOT NULL CHECK (year BETWEEN 2015 AND 2030),
    variant         VARCHAR(80),
    colour          VARCHAR(40),
    fuel_type       VARCHAR(20)     NOT NULL DEFAULT 'petrol'
                        CHECK (fuel_type IN ('petrol','diesel','cng','electric','hybrid')),
    price           NUMERIC(12,2)   NOT NULL CHECK (price > 0),
    cost_price      NUMERIC(12,2)   NOT NULL CHECK (cost_price > 0),
    vin             VARCHAR(17)     UNIQUE NOT NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'available'
                        CHECK (status IN ('available','sold','reserved','in_transit')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- sales ----------
CREATE TABLE IF NOT EXISTS sales (
    id              SERIAL PRIMARY KEY,
    customer_id     INTEGER         NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    vehicle_id      INTEGER         NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    salesperson_id  INTEGER         NOT NULL REFERENCES salespersons(id) ON DELETE RESTRICT,
    sale_date       DATE            NOT NULL,
    sale_price      NUMERIC(12,2)   NOT NULL CHECK (sale_price > 0),
    discount        NUMERIC(12,2)   NOT NULL DEFAULT 0 CHECK (discount >= 0),
    payment_method  VARCHAR(30)     NOT NULL
                        CHECK (payment_method IN ('cash','finance','lease','exchange')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- services ----------
CREATE TABLE IF NOT EXISTS services (
    id              SERIAL PRIMARY KEY,
    vehicle_id      INTEGER         NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    customer_id     INTEGER         NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    service_date    DATE            NOT NULL,
    service_type    VARCHAR(40)     NOT NULL
                        CHECK (service_type IN (
                            'routine_maintenance','oil_change','tyre_replacement',
                            'brake_service','engine_repair','body_work',
                            'electrical','ac_service','inspection','insurance_claim'
                        )),
    description     TEXT,
    cost            NUMERIC(10,2)   NOT NULL CHECK (cost > 0),
    status          VARCHAR(20)     NOT NULL DEFAULT 'completed'
                        CHECK (status IN ('scheduled','in_progress','completed','cancelled')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- inventory_log ----------
CREATE TABLE IF NOT EXISTS inventory_log (
    id              SERIAL PRIMARY KEY,
    vehicle_id      INTEGER         NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    action          VARCHAR(20)     NOT NULL
                        CHECK (action IN ('inbound','sold','transferred','reserved','returned')),
    notes           TEXT,
    logged_at       TIMESTAMP       NOT NULL DEFAULT NOW(),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- leads ----------
CREATE TABLE IF NOT EXISTS leads (
    id              SERIAL PRIMARY KEY,
    customer_id     INTEGER         REFERENCES customers(id) ON DELETE RESTRICT,
    vehicle_id      INTEGER         REFERENCES vehicles(id) ON DELETE RESTRICT,
    salesperson_id  INTEGER         REFERENCES salespersons(id) ON DELETE RESTRICT,
    source          VARCHAR(30)     NOT NULL
                        CHECK (source IN ('walk_in','website','phone','referral','auto_expo','social_media')),
    status          VARCHAR(20)     NOT NULL DEFAULT 'new'
                        CHECK (status IN ('new','contacted','qualified','negotiation','converted','lost')),
    notes           TEXT,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- expenses ----------
CREATE TABLE IF NOT EXISTS expenses (
    id              SERIAL PRIMARY KEY,
    category        VARCHAR(40)     NOT NULL
                        CHECK (category IN (
                            'rent','utilities','salaries','marketing',
                            'insurance','maintenance','supplies','logistics','miscellaneous'
                        )),
    amount          NUMERIC(12,2)   NOT NULL CHECK (amount > 0),
    description     TEXT,
    expense_date    DATE            NOT NULL,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- indexes ----------
CREATE INDEX idx_sales_date          ON sales (sale_date);
CREATE INDEX idx_sales_customer      ON sales (customer_id);
CREATE INDEX idx_sales_vehicle       ON sales (vehicle_id);
CREATE INDEX idx_services_date       ON services (service_date);
CREATE INDEX idx_services_vehicle    ON services (vehicle_id);
CREATE INDEX idx_leads_status        ON leads (status);
CREATE INDEX idx_leads_source        ON leads (source);
CREATE INDEX idx_leads_created       ON leads (created_at);
CREATE INDEX idx_vehicles_status     ON vehicles (status);
CREATE INDEX idx_inventory_vehicle   ON inventory_log (vehicle_id);
CREATE INDEX idx_expenses_date       ON expenses (expense_date);
CREATE INDEX idx_expenses_category   ON expenses (category);

-- ---------- updated_at trigger ----------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOR tbl IN SELECT unnest(ARRAY[
        'salespersons','customers','vehicles','sales',
        'services','leads','expenses'
    ])
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at
             BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
            tbl, tbl
        );
    END LOOP;
END;
$$;

COMMIT;
