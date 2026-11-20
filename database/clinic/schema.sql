-- ============================================================
-- AutoInsight demo database: Clinic (PostgreSQL 15+)
-- A multi-specialty hospital / clinic chain in India.
-- Database name: autoinsight_clinic
-- ============================================================

BEGIN;

-- ---------- departments ----------
CREATE TABLE IF NOT EXISTS departments (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(80)     UNIQUE NOT NULL,
    category        VARCHAR(20)     NOT NULL
                        CHECK (category IN ('clinical','surgical','diagnostic')),
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- doctors ----------
CREATE TABLE IF NOT EXISTS doctors (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(120)    NOT NULL,
    email               VARCHAR(255)    UNIQUE NOT NULL,
    phone               VARCHAR(15)     NOT NULL,
    department_id       INTEGER         NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    specialization      VARCHAR(120)    NOT NULL,
    consultation_fee    NUMERIC(10,2)   NOT NULL CHECK (consultation_fee >= 0),
    joined_on           DATE            NOT NULL,
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- patients ----------
CREATE TABLE IF NOT EXISTS patients (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(120)    NOT NULL,
    email               VARCHAR(255)    UNIQUE,
    phone               VARCHAR(15)     NOT NULL,
    gender              VARCHAR(10)     NOT NULL CHECK (gender IN ('male','female','other')),
    date_of_birth       DATE            NOT NULL,
    blood_group         VARCHAR(3)      NOT NULL
                            CHECK (blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    city                VARCHAR(100)    NOT NULL,
    state               VARCHAR(100)    NOT NULL,
    insurance_provider  VARCHAR(80),
    registered_on       DATE            NOT NULL,
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- appointments ----------
CREATE TABLE IF NOT EXISTS appointments (
    id                  SERIAL PRIMARY KEY,
    patient_id          INTEGER         NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    doctor_id           INTEGER         NOT NULL REFERENCES doctors(id)  ON DELETE RESTRICT,
    appointment_date    DATE            NOT NULL,
    visit_type          VARCHAR(20)     NOT NULL
                            CHECK (visit_type IN ('new','follow_up','emergency','teleconsult')),
    status              VARCHAR(20)     NOT NULL DEFAULT 'scheduled'
                            CHECK (status IN ('scheduled','completed','cancelled','no_show')),
    diagnosis           VARCHAR(160),
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- treatments (line items of a completed appointment) ----------
CREATE TABLE IF NOT EXISTS treatments (
    id                  SERIAL PRIMARY KEY,
    appointment_id      INTEGER         NOT NULL REFERENCES appointments(id) ON DELETE RESTRICT,
    name                VARCHAR(120)    NOT NULL,
    category            VARCHAR(20)     NOT NULL
                            CHECK (category IN ('consultation','lab_test','imaging','procedure',
                                                'surgery','medication','therapy')),
    cost                NUMERIC(12,2)   NOT NULL CHECK (cost >= 0),
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- invoices (one per completed appointment) ----------
CREATE TABLE IF NOT EXISTS invoices (
    id                  SERIAL PRIMARY KEY,
    appointment_id      INTEGER         UNIQUE NOT NULL REFERENCES appointments(id) ON DELETE RESTRICT,
    patient_id          INTEGER         NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    invoice_date        DATE            NOT NULL,
    gross_amount        NUMERIC(12,2)   NOT NULL CHECK (gross_amount >= 0),
    discount_amount     NUMERIC(12,2)   NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    insurance_covered   NUMERIC(12,2)   NOT NULL DEFAULT 0 CHECK (insurance_covered >= 0),
    net_amount          NUMERIC(12,2)   NOT NULL CHECK (net_amount >= 0),
    payment_status      VARCHAR(20)     NOT NULL DEFAULT 'pending'
                            CHECK (payment_status IN ('paid','pending','partially_paid','written_off')),
    payment_method      VARCHAR(20)
                            CHECK (payment_method IN ('cash','card','upi','insurance')),
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ---------- indexes ----------
CREATE INDEX IF NOT EXISTS idx_appointments_date     ON appointments (appointment_date);
CREATE INDEX IF NOT EXISTS idx_appointments_patient  ON appointments (patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_doctor   ON appointments (doctor_id);
CREATE INDEX IF NOT EXISTS idx_treatments_appt       ON treatments (appointment_id);
CREATE INDEX IF NOT EXISTS idx_invoices_patient      ON invoices (patient_id);
CREATE INDEX IF NOT EXISTS idx_invoices_date         ON invoices (invoice_date);
CREATE INDEX IF NOT EXISTS idx_doctors_department    ON doctors (department_id);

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
    FOREACH tbl IN ARRAY ARRAY['departments','doctors','patients','appointments','invoices']
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()', tbl, tbl);
    END LOOP;
END;
$$;

COMMIT;
