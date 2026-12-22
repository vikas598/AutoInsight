# AutoInsight

AutoInsight is a multi-agent conversational AI data analyst for PostgreSQL databases. It lets non-technical users ask
questions about business data in plain language, run forecasts, segmentations and anomaly checks, and propose data
changes that pass a safety pipeline and, when risky, wait for an admin's approval. A Supervisor/Router agent hands work
to specialist agents for SQL generation and ML analytics, supported by deterministic tools for schema introspection,
safety validation and visualization — all coordinated through LangGraph.

It ships with four built-in demo databases (a car dealership, a retailer, a hospital and a synthetic Indian stock
market), works with any PostgreSQL database added by URI, lets each user keep several databases open at once, and has
accounts with admin and analyst roles. For a guided walkthrough, see [docs/DEMO.md](docs/DEMO.md).

| Layer | Stack |
|---|---|
| Backend | Python 3.12, FastAPI, LangGraph, SQLAlchemy, sqlglot, scikit-learn, statsmodels, reportlab |
| Database | PostgreSQL 15+ (four demo databases with synthetic data, or any database by URI) |
| App store | SQLite (`backend/data/app.db`): accounts, sessions, paused approvals, chat history, connections |
| LLM | Any OpenAI-compatible provider — Groq (default, free tier), OpenAI, Together, or a custom endpoint |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |

---

## Project layout

```
AutoInsight/
├── backend/
│   ├── app/
│   │   ├── agents/              # supervisor, sql_agent, ml_agent
│   │   ├── services/            # schema, safety pipeline, SQL executor, ML models, visualization, audit log, …
│   │   ├── api/main.py          # FastAPI routes (route list at the top of the file)
│   │   ├── auth.py              # accounts, sessions, roles
│   │   ├── connections.py       # several databases: built-in list, databases added by URI, engines
│   │   ├── builtin_connections.json  # the demo databases and their profiles / insights / overview specs
│   │   ├── profiles.py          # what the AI Analyst knows about each database
│   │   ├── insights.py          # forecast / segmentation / anomaly specs → validated SQL
│   │   ├── overview.py          # Overview dashboard specs → validated SQL
│   │   ├── demo_reset.py        # restore a demo database's seed data
│   │   ├── graph.py             # LangGraph wiring
│   │   ├── db.py                # read / write engines per database
│   │   ├── llm.py               # provider-agnostic LLM client
│   │   └── .env.example         # template for your .env
│   ├── test/                    # test scripts (see section 5)
│   ├── eval/                    # SQL-agent accuracy evaluation: gold questions + runner (see section 6)
│   ├── data/                    # app store and encryption key (created at runtime, git-ignored)
│   ├── logs/                    # audit.jsonl — append-only audit trail (git-ignored)
│   ├── reports/                 # generated PDF reports (git-ignored)
│   ├── requirements.txt
│   └── run_api.py               # starts the API on :8000
├── database/
│   ├── schema.sql, seed.sql, generate_seed_data.py   # the car dealership
│   ├── retail/ clinic/ markets/ # the other demo databases (same three files each)
│   ├── db_users.sql             # restricted reader / writer roles
│   ├── setup_demo.py            # builds every demo database
│   ├── setup_sample.py          # loads the Chinook sample, to try a database AutoInsight has never seen
│   └── verify_seed_data.py      # checks the generated data without a database
├── docs/DEMO.md                 # a 10-minute demo script
├── frontend/                    # React + Vite app (dev server on :5173); vercel.json for deployment
├── pyproject.toml / uv.lock     # Python dependencies (uv)
└── README.md
```

---

## Prerequisites

- **Python 3.12**. [uv](https://docs.astral.sh/uv/) is recommended, but plain `pip` + `venv` also works.
- **PostgreSQL 15 or newer**, with `psql` on your `PATH`, and the password for the `postgres` superuser.
- **Node.js 18+** and npm.
- **An LLM API key.** A free Groq key from <https://console.groq.com/keys> is enough for development.

---

## 1. Create and seed the database

All commands below run from the project root. On Windows, use the same commands in PowerShell; `psql` will ask for
the `postgres` password.

### 1.1 Create the database

```bash
psql -U postgres -c "CREATE DATABASE autoinsight;"
```

The database **must** be called `autoinsight`, because `db_users.sql` grants privileges on that name.

### 1.2 Create the tables

```bash
psql -U postgres -d autoinsight -f database/schema.sql
```

This creates eight tables: `salespersons`, `customers`, `vehicles`, `sales`, `services`, `inventory_log`, `leads`
and `expenses`. It also adds `updated_at` triggers to them. You can check the result with
`psql -U postgres -d autoinsight -c "\dt"`.

### 1.3 Create the restricted roles

The app never connects as a superuser. It uses two roles:

| Role | Privileges | Used for |
|---|---|---|
| `autoinsight_reader` | `SELECT` only | every read query, schema introspection, ML data fetches |
| `autoinsight_writer` | `SELECT, INSERT, UPDATE, DELETE` (no DDL, no `TRUNCATE`) | approved writes from the Safety Pipeline |

The script sets the default passwords to `autoreader` and `autowriter`. Change them in `database/db_users.sql`
before you run it if you want different ones. Then run:

```bash
psql -U postgres -d autoinsight -f database/db_users.sql
```

Run this **after** `schema.sql`, because the grants only cover tables that already exist.

### 1.4 Load the seed data

```bash
psql -U postgres -d autoinsight -f database/seed.sql
```

This loads three years (Jan 2022 – Dec 2024) of synthetic Indian dealership data:

| Table | Rows |
|---|---|
| salespersons | 15 |
| customers | 500 |
| vehicles | 200 |
| sales | 800 |
| services | 600 |
| inventory_log | 400 |
| leads | 1200 |
| expenses | 300 |

The data has patterns planted on purpose so the ML features have something to find:
- Seasonal sales peaks in March and October, for forecasting.
- Budget, mid-range and premium customer tiers, for clustering.
- 5 anomalous sales and 2 anomalous service bills, for anomaly detection.
- Lead conversion rates that differ by lead source.

> Because the seed data ends in December 2024, ask questions with explicit years ("revenue by month in 2024").
> A relative range like "last 2 years" will find no rows.

### 1.5 (Optional) Regenerate `seed.sql`

The generator uses only the Python standard library. It is deterministic (`SEED = 42`), so every run produces the
same file. Regenerate only if you have changed the row counts, date range or planted patterns at the top of
`generate_seed_data.py`:

```bash
python database/generate_seed_data.py -o database    # writes database/seed.sql
```

### 1.6 Resetting / re-seeding

`seed.sql` inserts fixed IDs, and `schema.sql` creates triggers. That means neither script can run a second time
against a database that already has data. To get back to a clean seed (for example, after test runs have added
rows), drop the database and repeat steps 1.1 to 1.4:

```bash
psql -U postgres -c "DROP DATABASE autoinsight;"
psql -U postgres -c "CREATE DATABASE autoinsight;"
psql -U postgres -d autoinsight -f database/schema.sql
psql -U postgres -d autoinsight -f database/db_users.sql
psql -U postgres -d autoinsight -f database/seed.sql
```

The roles are created only if they don't already exist, so `db_users.sql` is safe to run again.

### 1.7 Built-in demo databases (dealership, retail, clinic, markets)

One script builds every built-in demo database on your local server, applies the schema, grants the two app roles
(taken from `DATABASE_URL_READ` / `DATABASE_URL_WRITE` in `.env`) and loads the seed data. It asks for the
`postgres` password, or reads it from `PGPASSWORD`, and never stores it.

```bash
python database/setup_demo.py                  # build every demo database that doesn't exist yet
python database/setup_demo.py --reset retail   # drop and rebuild one (restores its demo data)
```

| Name | Database | Contents |
|---|---|---|
| `dealership` | `autoinsight` | Car dealership (steps 1.1–1.4 above) |
| `retail` | `autoinsight_retail` | Retailer: stores, customers, products, inventory, orders, order items, returns |
| `clinic` | `autoinsight_clinic` | Hospital: departments, doctors, patients, appointments, treatments, invoices |
| `markets` | `autoinsight_markets` | **Synthetic** Indian market data: 14 fictional NSE-style companies, an index, gold, silver, investors, trades |

All cover Jan 2022 – Dec 2024 and have planted patterns for forecasting, segmentation and anomaly detection
(listed at the top of each `generate_seed_data.py`). The market data is made up for education and demos — the
companies are fictional and nothing in it is investment advice.

To change a generator and check the result without a database: `python database/verify_seed_data.py`.

---

## 2. Configure the backend

Copy the template and fill it in:

```bash
cp backend/app/.env.example backend/.env
```

`load_dotenv()` searches upward from `backend/app/`, so it will find `.env` in either `backend/` or the project
root. Keep only one, so the two can't disagree.

```ini
# Must match the passwords in database/db_users.sql
DATABASE_URL_READ=postgresql://autoinsight_reader:autoreader@localhost:5432/autoinsight
DATABASE_URL_WRITE=postgresql://autoinsight_writer:autowriter@localhost:5432/autoinsight
DATABASE_URL=postgresql://autoinsight_reader:autoreader@localhost:5432/autoinsight

# Encrypts the URIs of databases added in the app. If it is missing or not a valid key, the backend
# generates one in backend/data/fernet.key (git-ignored). Changing it makes saved URIs unreadable.
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
FERNET_KEY=<generated key>

LLM_PROVIDER=groq                       # groq | openai | together
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.3-70b-versatile       # SQL generation, narration
LLM_FAST_MODEL=llama-3.1-8b-instant     # intent classification
# LLM_BASE_URL=http://localhost:11434/v1   # only for custom endpoints (Ollama, vLLM, ...)

# Optional
# SAFETY_RISK_THRESHOLD=30
# AUDIT_LOG_PATH=logs/audit.jsonl
LOG_LEVEL=INFO
```

Never commit `.env`. It is already git-ignored.

---

## 3. Install Python dependencies

**With uv (recommended).** From the project root:

```bash
uv sync
```

This creates `.venv/` from `uv.lock`, using Python 3.12.

**With pip.** From the project root:

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r backend/requirements.txt
```

`requirements.txt` includes everything the app uses, including `statsmodels` (forecasting runs on SARIMA/ARIMA) and
`matplotlib`. `prophet` and `pmdarima` are not needed.

Check that the database connection works. This script looks for `.env` in `database/` and the project root, but not
in `backend/`, so if your `.env` is in `backend/`, copy it to one of those places first:

```bash
python database/test_db.py
```

---

## 4. Run the app

You need two terminals. Activate the virtual environment in the backend terminal first. With uv, you can instead
start each Python command with `uv run`.

**Backend** (port 8000). Run it from `backend/`, because the audit log and reports use paths relative to that folder:

```bash
cd backend
python run_api.py
```

- Health check: <http://localhost:8000/api/health>
- Swagger UI: <http://localhost:8000/docs>

**Frontend** (port 5173):

```bash
cd frontend
npm install      # first time only
npm run dev
```

Open <http://localhost:5173>. The Vite dev server forwards `/api/*` to `localhost:8000`, so the backend must be
running. The app has these pages: Overview, AI Analyst (chat), Insights & Forecasts, Action Center (write
approvals and audit trail) and Data & Settings. Each page works on one database at a time, except the Action
Center, which covers all of them.

For a production build of the frontend, run `npm run build`. The output goes to `frontend/dist/`.

### 4.1 Accounts: log in and sign up

Every page except the homepage needs an account. Open the app and choose **Create an account**.

- **The first account on a new installation becomes the admin.** Everyone who signs up after that is an
  **analyst**. Admins can change roles on the **Users** page (there is always at least one admin).
- **Analysts** ask questions, run analyses and propose data changes. A proposed change waits for an admin; the
  analyst can withdraw it until then. **Admins** approve changes on any database and see everyone's proposals and
  the full audit log, which records who asked for each change and who decided it.
- **Private work:** conversations, PDF reports and databases added by URI belong to the account that created them.
  The built-in databases are shared, but each account keeps its own list of connected databases.
- **Security:** passwords are hashed with scrypt; the session is an HttpOnly cookie that expires after 7 days or on
  logout; repeated wrong passwords are locked out for a while. Set `COOKIE_SECURE=true` in `.env` when the app is
  served over HTTPS.

### 4.2 Working with several databases

Up to five databases can be connected at once, and you switch between them from the top bar or the sidebar's
**Databases** list. On first start only the car dealership is connected. Use **Connect or manage** to connect the
other built-in demo databases (build them first, see 1.7) or to add any PostgreSQL database by URI.

- **Each database keeps its own work.** The URL names the database (`#/db/retail/analyst`), so each database has its
  own conversation and results. Switching away and back finds them where you left them, and two browser tabs can
  work on two databases at the same time.
- **Approvals follow their database.** The Action Center lists pending changes from every database, each labelled
  with its database. Approving one runs it on the database it was proposed for, whichever database you are viewing.
  The audit log records the database of every entry and can be filtered by it.
- **Databases added by URI** are tested before they are saved, stored encrypted, and never sent back to the browser.
  Every query runs in a read-only transaction. Data changes are only possible if you also give a write URI, or
  explicitly allow changes through the read URI.
- **Insights & Forecasts work on every database.** Each database has an *insights spec* saying what to forecast
  (e.g. number of orders, revenue), what to group (customers, patients, investors) and which records to check for
  unusual values. The demo databases have curated specs (in `builtin_connections.json`); a database added by URI
  gets one proposed by the LLM. Every spec is checked against the real schema before use, and the SQL is built by
  code from it, never written by the LLM. Without a usable spec, only a record-count forecast is offered.
- **Every database has an Overview.** Its key figures (with a comparison to the previous full year), monthly trend,
  top-N breakdowns and status chart come from an *overview spec*: curated for the demo databases, proposed by the
  LLM for a database added by URI, or a basic record-count dashboard when nothing better fits. Like the Insights
  specs, it is validated against the schema and compiled to SQL by code (`backend/app/overview.py`).
- **The AI Analyst adapts to each database.** Every database has a *profile*: what business it belongs to, its
  currency, the period its data covers, business terms ("revenue means …") and suggested questions. The demo
  databases have hand-written profiles in `backend/app/builtin_connections.json`; a database added by URI gets one
  generated by the LLM from its schema and a sample of its values the first time it is opened (cached until its
  schema changes). Questions like "this year" are read relative to the latest date in the data.
- **Any schema works.** Tables in every schema the read login can see are used (`sales.orders` outside `public`).
  For databases with more than 30 tables, only the tables relevant to each question are sent to the LLM.

To try a database AutoInsight has never seen, load the open-source Chinook sample (a music store) and add it by URI:

```bash
python database/setup_sample.py chinook     # asks for the postgres password; prints the URIs to add
```

The built-in list lives in `backend/app/builtin_connections.json`. The API is described at the top of
`backend/app/api/main.py`: data routes are under `/api/db/{connection_id}/…`, and approvals, audit and reports
are shared across databases.

---

## 5. Smoke tests

The scripts in `backend/test/` are standalone smoke tests that print a report. Run them from `backend/` with
`PYTHONPATH` set so they can import `app`:

```bash
cd backend
# macOS/Linux / Git Bash
PYTHONPATH=. python test/test_llm.py
# PowerShell
$env:PYTHONPATH="."; python test/test_llm.py
```

Run them in this order, from the lowest layer to the highest:

1. `test_llm.py` — the LLM provider is reachable and JSON mode works
2. `test_schema.py` — schema introspection and enrichment
3. `test_sql_agent.py` — natural-language read queries become SQL that runs
4. `test_safety_pipeline.py` — dangerous writes are blocked at the right stage
5. `test_write_flow.py` — full approve/reject interrupt cycle against the real DB
6. `test_ml_agent.py` — forecasting, clustering and anomaly detection
7. `test_visualization.py` — chart-type selection and PDF export
8. `test_insights.py`, `test_action_center.py`, `test_data_settings.py` — API endpoints for each page

These need no LLM, and use a throwaway app store and audit log:

- `test_sql_guards.py`, `test_phase3.py` — SQL validation, risk scoring on real primary keys, large-schema handling
- `test_auth.py` — accounts, sessions, roles, per-user privacy
- `test_phase4.py` — Insights on all four demo databases, spec validation
- `test_phase5.py` — the Overview on all four demo databases, checked against direct SQL
- `test_phase6.py` — resetting a demo database (changes the clinic's data, then restores it)

`test_write_flow.py` writes to the database. Each run adds one test lead. To remove them:

```sql
DELETE FROM leads WHERE notes LIKE 'test-%';
```

You can also reseed from scratch (see [1.6](#16-resetting--re-seeding)).

---

## 6. Evaluating the SQL agent

`backend/eval/` measures execution accuracy of the SQL agent on the dealership database. `dealership_gold.json`
holds questions with hand-written reference SQL; a question counts as correct when the agent's result set matches
the reference's (columns matched by value, numbers within a small tolerance, row order ignored unless the question
is marked `ordered`). It calls the LLM, so it needs the `.env` from section 2 and the seeded dealership database.
Run it from `backend/` with the virtualenv active:

```bash
python eval/run_eval.py                 # one run over all gold questions
python eval/run_eval.py --runs 3        # repeat (LLM output varies) and report the mean
python eval/run_eval.py --ids Q06 Q17   # only these questions
python eval/run_eval.py --check-gold    # just verify every gold query runs
```

---

## 7. Deployment

The app can be hosted with the frontend on Vercel and the backend on Render (or any host that runs
`python run_api.py`), against a hosted PostgreSQL database.

- **Frontend:** deploy `frontend/` to Vercel. [frontend/vercel.json](frontend/vercel.json) rewrites `/api/*` to the
  backend's URL (edit the `destination` to your own backend) and sends every other path to `index.html`, so the
  single-page app's routes work on refresh.
- **Backend:** set the variables from section 2 as environment variables on the host (`DATABASE_URL_READ`,
  `DATABASE_URL_WRITE`, `FERNET_KEY`, `LLM_*`), and `COOKIE_SECURE=true`, since the site is served over HTTPS. Install
  with `pip install -r backend/requirements.txt`. `backend/data/` (the app store and key) is git-ignored and
  created at runtime, so use persistent storage if accounts and history must survive restarts.
- **Database:** the built-in demo databases are created on the hosted server by `database/setup_demo.py`, which now
  connects with `sslmode=require` (what most hosted PostgreSQL services expect). A local server without SSL will
  refuse that: remove `sslmode="require"` from `connect()` in `setup_demo.py` for a local setup.
- The backend connects with the `postgresql+psycopg2` driver for the two URLs and strips stray whitespace from
  them, so a plain `postgresql://…` URL pasted into the host's settings works.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `password authentication failed for user "autoinsight_reader"` | The passwords in `.env` don't match the ones in `db_users.sql`. |
| `permission denied for table ...` | `db_users.sql` was run before `schema.sql`. Run `db_users.sql` again. |
| `duplicate key value` or `trigger ... already exists` when seeding | The database already has data. Follow [1.6](#16-resetting--re-seeding). |
| `ModuleNotFoundError: No module named 'app'` | Run from `backend/`, with `PYTHONPATH=.` for the test scripts. |
| Frontend shows network errors | The backend isn't running on port 8000. |
| LLM returns empty / `json_validate_failed` | You're using a reasoning model. Switch to `llama-3.3-70b-versatile`. |
| Code changes don't seem to apply (Windows) | Delete the `__pycache__` folders under `backend/app` and restart the API. The auto-reloader sometimes stalls on Windows; stopping and starting `run_api.py` always works. |
| "The AI service's daily usage limit has been reached" | Groq's free tier allows about 200,000 tokens a day per model. Wait (the message says how long), switch `LLM_MODEL`, or use a paid tier. Insights and the Overview still work without the LLM. |
| Every page asks you to log in | Expected: create an account. The first account on a new installation becomes the admin. |
| A demo database's data was changed during a demo | As an admin: **Connect or manage** → the reset button next to it. Or `python database/setup_demo.py --reset <name>`. |
