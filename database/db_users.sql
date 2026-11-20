-- ============================================================
-- AutoInsight Database Users & Privileges
-- Run AFTER schema.sql, connected as the DB superuser / owner
-- ============================================================
-- Two restricted users:
--   autoinsight_reader  — SELECT only  (used by SQL Agent read path)
--   autoinsight_writer  — SELECT + DML (used by SQL Agent write path,
--                         gated behind the Safety Pipeline)
--
-- Neither user can CREATE / DROP / ALTER / TRUNCATE anything.
-- ============================================================

BEGIN;

-- ---- 1. Create roles (idempotent) ----

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoinsight_reader') THEN
        CREATE ROLE autoinsight_reader WITH LOGIN PASSWORD 'autoreader';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoinsight_writer') THEN
        CREATE ROLE autoinsight_writer WITH LOGIN PASSWORD 'autowriter';
    END IF;
END;
$$;

-- ---- 2. Revoke default public access ----

REVOKE ALL ON DATABASE autoinsight FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- ---- 3. Grant schema usage ----

GRANT CONNECT ON DATABASE autoinsight TO autoinsight_reader;
GRANT CONNECT ON DATABASE autoinsight TO autoinsight_writer;

GRANT USAGE ON SCHEMA public TO autoinsight_reader;
GRANT USAGE ON SCHEMA public TO autoinsight_writer;

-- ---- 4. Table-level privileges ----

-- Reader: SELECT only on every table
GRANT SELECT ON ALL TABLES IN SCHEMA public TO autoinsight_reader;

-- Writer: SELECT + INSERT + UPDATE + DELETE (no TRUNCATE, no DDL)
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO autoinsight_writer;

-- Writer needs sequence usage for INSERTs with SERIAL columns
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO autoinsight_writer;

-- ---- 5. Default privileges for future tables ----
--    (so new tables created by the owner inherit the same grants)

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO autoinsight_reader;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO autoinsight_writer;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO autoinsight_writer;

-- ---- 6. Explicit denials (belt-and-suspenders) ----

-- No DDL for either role
REVOKE CREATE ON SCHEMA public FROM autoinsight_reader;
REVOKE CREATE ON SCHEMA public FROM autoinsight_writer;

-- ---- 7. Statement timeout (safety net) ----
--    Queries killed after 30 seconds — matches Safety Pipeline config

ALTER ROLE autoinsight_reader SET statement_timeout = '30s';
ALTER ROLE autoinsight_writer SET statement_timeout = '30s';

COMMIT;

-- ============================================================
-- REMINDER: 'autoreader' and 'autowriter'
-- with strong passwords, then store them in .env encrypted
-- with Fernet (see Phase 1 Build Plan, Step 0).
-- ============================================================
