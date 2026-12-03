# AutoInsight — Summer Training Report: Main Body Content

> Prepared from the AutoInsight repository (`D:\projects\AutoInsight`, branch `main`, last commit `c8b7759`). Every figure in this document is taken from the code, the commit history, the live demo databases or a test run on the development machine, unless it is marked `[NEEDS USER INPUT: …]`. Written in the first person singular for a solo project.

---

## PROJECT CONTEXT (compiled before writing the chapters)

| # | Item | Value extracted from the repository |
|---|---|---|
| 1 | Project name & tagline | **AutoInsight** — "Multi-agent conversational AI data analyst for PostgreSQL databases" (FastAPI title and description, `backend/app/api/main.py`) |
| 2 | Short description | AutoInsight lets non-technical users ask questions about business data in plain language, run forecasts, segmentations and anomaly checks, and propose data changes that pass a six-stage safety pipeline and, when risky, wait for an administrator's approval. A Supervisor agent routes each request to a SQL agent or an ML agent, backed by deterministic services for schema introspection, safety validation and visualization, all orchestrated with LangGraph. |
| 3 | Tech stack | **Backend:** Python 3.12.7, FastAPI 0.143, Uvicorn 0.54, LangGraph 1.2.14 (+ `langgraph-checkpoint-sqlite` 3.1.3), LangChain-core 1.6.9, SQLAlchemy 2.1.4, psycopg2 2.9.13, sqlglot 30.22, OpenAI Python SDK 3.28 (used against Groq's OpenAI-compatible endpoint), scikit-learn 1.9.1, statsmodels 0.15, pandas 3.0.6, NumPy 2.5.4, ReportLab 5.0.1, Matplotlib 3.11.2, cryptography 50.0.2, Pydantic 2.14. **Databases:** PostgreSQL 17.6 (analysed data), SQLite (application store). **Frontend:** React 18.3.1, TypeScript 5.9.3, Vite 5.4.21, Tailwind CSS 3.4.19, Recharts 2.15.4, lucide-react 0.460. **External API:** Groq LLM API (configured model `openai/gpt-oss-20b`; the README recommends `llama-3.3-70b-versatile` / `llama-3.1-8b-instant`). **Deployment target:** local workstation (backend on port 8000, Vite dev server on 5173). |
| 4 | Architecture pattern | Multi-agent orchestration (LangGraph state machine with a human-in-the-loop interrupt) inside a layered client–server web application: React SPA → REST API (FastAPI) → agents → deterministic services → PostgreSQL / SQLite. |
| 5 | Directory structure | `backend/app/{agents, services, api}` + top-level modules (`auth.py`, `connections.py`, `profiles.py`, `insights.py`, `overview.py`, `graph.py`, `routing.py`, `state.py`, `llm.py`, `db.py`, `demo_reset.py`); `backend/test/` (18 scripts); `database/` (schemas, seed generators, setup scripts for four demo databases); `frontend/src/{pages, components, hooks, lib}`; `docs/DEMO.md`. |
| 6 | Entities / data models | 4 demo PostgreSQL databases with 26 tables and 1 view in total (dealership 8, retail 7, clinic 6, markets 5 + `daily_returns` view); SQLite app store with 8 tables (`users`, `auth_sessions`, `connections`, `user_connections`, `profiles`, `session_history`, LangGraph `checkpoints` and `writes`); in-memory models `AutoInsightState`, `Assessment`, `Profile`, `Schema/TableInfo/ColumnInfo`, `ConnectionInfo`, `User`. |
| 7 | Endpoints / nodes | 26 REST routes (1 health, 4 auth, 2 users, 6 connections, 8 per-database, 5 cross-database: pending approvals, approve, audit, report, download); 5 LangGraph nodes (`supervisor`, `sql_agent`, `ml_agent`, `wait_approval`, `respond`); 7 intents. |
| 8 | External integrations | Groq (or any OpenAI-compatible LLM endpoint: OpenAI, Together, Ollama/vLLM via `LLM_BASE_URL`); PostgreSQL servers added by URI; the open-source Chinook sample database (downloaded and SHA-256-verified by `database/setup_sample.py`). |
| 9 | Testing | 17 standalone Python test/smoke scripts using FastAPI's `TestClient` and direct calls; 6 of them return a non-zero exit code on failure. `pytest` is installed but the scripts are not written as pytest test functions. |
| 10 | Existing docs | `README.md` (408 lines), `docs/DEMO.md` (10-minute demo script), `AUTOINSIGHT_CONTEXT.md` (design handoff, git-ignored), extensive module docstrings. |
| 11 | Commit history | 20 commits on 6 distinct days, from 11 Oct 2026 ("setup done") to 20 Nov 2026 ("phase 6 – polish and demo readiness"). |
| 12 | LOC per module | Backend application Python ≈ 7,700 (agents 1,091; services 2,772; API 808; other modules ≈ 3,000) plus a 1,402-line JSON configuration of the demo databases; backend tests 2,280; database scripts 2,805 Python + 645 SQL DDL; frontend 8,664 lines of TypeScript/TSX across 68 files. |

### Project phases inferred from the commit history

| Phase | Dates | Commits | Outcome |
|---|---|---|---|
| Phase 1 — Core build | 11–13 Oct 2026 | 10 | Environment set-up, LangGraph skeleton, SQL agent, Safety Pipeline, write path with approval, ML agent, PDF reports, first React frontend (Overview, AI Analyst, Insights, Action Center) |
| Phase 2 — Presentation | 2 Nov 2026 | 2 | Public homepage, improved result summaries, animations, README |
| Phase 3 — Hardening | 18 Nov 2026 | 1 | Graph fix and sensitive-query handling |
| Phase 4 — Generalisation (internal phases 0–6) | 20 Nov 2026 | 7 | Nested-DML bypass closed and CTE support (phase 0); three new demo databases (1); several databases at once (2); domain-agnostic analyst plus accounts and roles (3); insights on every database (4); overview on every database (5); demo reset and polish (6) |

`[NEEDS USER INPUT: exact summer training period dates — the commit history spans 11 Oct – 20 Nov 2026]`
`[NEEDS USER INPUT: guide name and designation]`

---

# CHAPTER 1 — PROBLEM FORMULATION

## 1.1 Introduction about the Company

`[NEEDS USER INPUT: AutoInsight was built as a self-driven project, not at a host organisation. If the training was done under an organisation, replace this section with its name, address and profile.]`

Because I built AutoInsight as a self-driven project, I have treated the "company" in this report as the target enterprise the software is designed for: **small and mid-sized Indian businesses that keep their operational records in a relational database but do not employ a data analyst.** I chose this segment deliberately, and the four demo databases that ship with the project are modelled on four representative members of it — an automobile dealership, a multi-category retailer, a multi-specialty hospital and a stock-market research desk.

India's micro, small and medium enterprise (MSME) sector is very large. The Ministry of MSME reports roughly 6.3 crore enterprises, and the sector accounts for close to a third of the country's GDP. Within it, the businesses that matter for this project are the more organised ones: a car dealership with a sales floor, a service workshop and a leads pipeline; a retail chain with a dozen stores and an online channel; a hospital with ten departments and forty doctors. Such businesses usually run a billing or ERP package, a dealer-management system or a hospital information system, and nearly all of these store their data in a relational database such as PostgreSQL, MySQL or SQL Server.

Their operations produce exactly the kind of data that AutoInsight's demo databases contain. The dealership database records 15 salespersons, 500 customers, 200 vehicles, about 800 sales, 600 service jobs, roughly 1,200 leads and 300 expense entries over three years (January 2022 – December 2024). The retail database holds 12 stores, 1,500 customers, 240 products, 5,866 orders and 11,616 order lines; the clinic database holds 2,500 patients, 9,865 appointments, 20,599 treatments and 8,341 invoices; the markets database holds 17 instruments, 12,580 daily price rows and 11,269 investor trades. These volumes, which I measured on the live demo databases, are realistic for a single-site or regional business.

The pain points of this segment follow from its size. Owners and managers need answers every day — which models sold best this quarter, which store is under-performing, what share of appointments were no-shows, how much revenue to expect next month — but the people who can write SQL against the database are either an external vendor or a single IT person who is busy keeping systems running. Reports that the packaged software does not already provide take days to arrive, and ad-hoc questions often go unanswered. When a manager does need to correct a record (cancel a lead, fix a wrong price, mark a vehicle as reserved), the change is either made directly in the database by whoever has access, with no record of who asked for it, or it waits in a queue. AutoInsight is designed for this enterprise profile: it gives the manager a plain-language interface to their own database, and it makes every data change pass explicit checks and, if risky, an approval step with a permanent audit trail.

*(Word count: 506 words, excluding code and diagrams)*

## 1.2 Introduction about the Problem

The problem AutoInsight solves is the **gap between the people who own business questions and the people who can query the database that holds the answers.** Every one of the target businesses above has its answers sitting in tables. "What was our total revenue this year?" is a single `SUM` over the orders table; "which product categories brought in the most revenue in 2024?" is a three-table join with a `GROUP BY`. The data is there, the computation is trivial for a database, yet the manager who asks cannot get the answer without help, because getting it requires knowledge of SQL, of the schema (table and column names, foreign keys, which status values mean "cancelled"), and of the business rules that turn raw rows into a meaningful figure.

That last point is easy to underestimate. In the retail database, "revenue" has to exclude orders whose status is `cancelled` or `returned`; in the clinic database "billed revenue" means `SUM(invoices.net_amount)` while "collected revenue" counts only invoices with `payment_status = 'paid'`; in the dealership a vehicle's margin is `sales.sale_price` minus `vehicles.cost_price`. I wrote these rules into the project as each database's *glossary* precisely because a naïve query gives a plausible but wrong number. A manager who gets help from a junior colleague with spreadsheet skills is exposed to exactly this risk.

The people who suffer from the gap are the managers and owners of these businesses, and the frequency is daily: operational questions arise continuously, while the people able to answer them are scarce. The cost appears in three forms. The first is **delay**: a question that needs a custom query waits for a technical person, so decisions are taken on intuition or on last month's static report. The second is **error**: data exported to spreadsheets is filtered and summed by hand, business rules are applied inconsistently, and different people arrive at different figures for the same measure. The third is **risk on the write side**: when someone with database access corrects records directly, an `UPDATE` with a missing or wrong `WHERE` clause can change every row of a table, and there is typically no preview, no approval and no log of who asked for the change and who carried it out.

The current workarounds fall short in predictable ways. Fixed reports built into the business software answer only the questions their vendor anticipated. Exporting tables to Excel moves the problem rather than solving it: the manager still needs to know which tables to export and how to combine them, and the export is stale as soon as it is made. Hiring a data analyst is not affordable for most businesses of this size, and an external vendor bills for every new report. General-purpose BI dashboards (discussed in Section 1.3) require someone to model the data and design the dashboards first, which again needs technical skill. Finally, asking a general chatbot to "write SQL" without connecting it to the database produces queries against guessed table names that the manager cannot verify, and offers no safety for data changes at all.

Analytical questions make the gap wider still. A manager who wants to know how many orders to expect next quarter, which customers form natural groups, or which transactions look suspicious needs time-series forecasting, clustering or anomaly detection — techniques that sit outside both SQL and spreadsheets. The demo data that I generated contains exactly such patterns (seasonal peaks in March and October for the dealership, a Diwali peak in October–November for the retailer, budget/mid-range/premium customer tiers, and a handful of planted anomalous transactions such as a 96 % discount or an order line priced at ₹1 against a ₹74,999 MRP), and none of them can be found by a non-technical user with today's tools.

`[NEEDS USER INPUT: optional — any survey, interview or published statistic on time spent waiting for reports in small businesses; I did not include invented figures.]`

*(Word count: 645 words, excluding code and diagrams)*

## 1.3 Present State of the Art

The idea of asking a database questions in natural language — **Text-to-SQL** — is an established research area, and the arrival of large language models (LLMs) has turned it into a product category. The research community measures progress on public benchmarks. The Spider benchmark (Yu et al., 2018) contains 10,181 questions and 5,693 unique SQL queries over 200 databases, and was designed to test generalisation to schemas a model has never seen. The BIRD benchmark (Li et al., 2023) goes further with 12,751 question–SQL pairs over 95 large, "dirty" databases, and reports that even strong LLMs remain well below human accuracy, mainly because real databases need external business knowledge to interpret correctly. Prompting techniques such as DIN-SQL (Pourreza and Rafiei, 2023) improve accuracy by decomposing the task (schema linking, classification, generation, self-correction). Two findings from this body of work shaped my design directly: models do much better when the prompt contains a compact, well-described schema with sample values, and they make confident mistakes when business definitions are missing.

On the product side, the leading approaches are the following.

| Product / approach | What it does | Strengths | Gaps relative to my target users |
|---|---|---|---|
| **Microsoft Power BI (Q&A and Copilot)** | Natural-language questions over a Power BI semantic model; Copilot generates report pages and DAX | Mature visuals, enterprise integration | Requires a modelled dataset built by a BI developer; licensing cost; read-only — no governed data changes |
| **Tableau (Ask Data, now Tableau Pulse / Einstein)** | Natural-language exploration over published Tableau data sources | Strong visual analytics | Requires curated data sources and Tableau licences; Ask Data itself was retired in favour of Pulse |
| **ThoughtSpot (Sage)** | Search- and LLM-driven analytics over a cloud data warehouse | Fast search UX, AI-generated answers | Enterprise pricing; expects a warehouse and a modelled "worksheet"; no write path |
| **Databricks AI/BI Genie** | Conversational analytics over Unity Catalog tables | Tight integration with the lakehouse | Only for data already in Databricks |
| **Vanna.ai (open source)** | Python library: retrieval-augmented Text-to-SQL trained on DDL, docs and example queries | Free, works on any database, self-hosted | A developer toolkit, not an end-user product: no accounts, no approval workflow, no forecasting, no safety pipeline for writes |
| **Metabase / Apache Superset** | Open-source BI with query builders and dashboards | Free and self-hostable | Questions are built through a GUI or SQL, not plain language; analytics limited to aggregates |

Taken together, the state of the art leaves four gaps that matter for a small business. First, **the enterprise products assume a data team**: each needs a semantic model, a curated data source or a warehouse before natural-language questions work, and their licences are priced for organisations with analytics budgets. Second, **almost every tool is read-only**. None of the products above lets a manager say "mark vehicle 5 as reserved" and have the change checked, previewed, risk-scored and routed to an approver; the only way to change data remains direct database access. Third, **predictive analytics is separate from conversational querying**: forecasting and clustering are offered as add-ons, require separate configuration, or are absent from the open-source tools. Fourth, **the open-source text-to-SQL libraries stop at query generation**: they do not provide authentication, roles, audit logging, read-only enforcement or multi-database switching, which an organisation needs before letting non-technical staff near production data.

AutoInsight is positioned in this gap. It is self-hostable and free apart from LLM usage, works directly on any PostgreSQL database added by URI (no modelling step: the schema is introspected and described automatically), combines querying with three classical ML analyses, and — its most distinctive feature — puts every requested data change through a deterministic safety pipeline with human approval and an append-only audit log.

*(Word count: 592 words, excluding code and diagrams)*

## 1.4 Need of Computerization

The process I set out to improve is already partly computerised — the data lives in a database — but the step between a question and an answer is manual, slow and error-prone. Computerising that step is the right approach because every part of it can be expressed as a precise, repeatable transformation: a question becomes SQL, SQL becomes rows, rows become a narrative and a chart, and a requested change becomes a scored, previewed, approved and logged transaction. Each of these transformations is exactly the kind of work software does better than a person under time pressure.

**Speed.** In AutoInsight a plain-language question is classified, translated to SQL, validated, executed and narrated in a single request. In my test run, a full read question — classification, SQL generation, execution and narration — took between about 1 and 32 seconds (median 25 s with the configured reasoning model on Groq's free tier), compared with the hours or days a manager waits for a custom report. The Overview and Insights pages do not need the LLM at all: their figures are compiled from a validated specification into SQL by code, so they are as fast as the database.

**Consistency.** A business rule written once in a database's profile ("revenue excludes cancelled and returned orders") is injected into every prompt for that database, and the dashboard KPIs are computed from the same declarative specification every time. Two managers asking the same question get the same definition applied, which is not true when figures are assembled by hand in spreadsheets.

**Safety and accountability that manual processes cannot offer.** A person running an `UPDATE` directly cannot see in advance how many rows it will touch unless they think to check; AutoInsight always runs a preview `SELECT` with the same `WHERE` clause, counts the affected rows and computes a risk score from four factors before anything executes. Destructive statements (`DROP`, `TRUNCATE`, `ALTER`, nested data-modifying CTEs) are rejected outright by parsing the SQL into a syntax tree. Every attempt — blocked, approved, rejected or failed — is appended to a JSON-lines audit log with who requested it and who decided it. No manual process records this reliably.

**Data-driven decisions beyond SQL.** Forecasting monthly revenue with a seasonal ARIMA model, segmenting customers with K-Means and choosing the number of segments by silhouette score, or ranking transactions by an Isolation Forest anomaly score are impossible to do by hand at any useful scale. Computerisation makes them available behind a single "Run" button.

**Scalability.** The same software works on the 8-table dealership database and on databases with hundreds of tables: the schema service discovers up to 300 relations, profiles the data, and for databases with more than 30 tables sends only the tables relevant to each question to the LLM. Up to five databases can be connected per user at once, each with its own conversation. A manual analyst does not scale this way.

*(Word count: 479 words, excluding code and diagrams)*

## 1.5 Proposed Software / Project

I propose and have built **AutoInsight, a multi-agent conversational AI data analyst for PostgreSQL databases.** A user logs in through a web browser, picks one of their connected databases, and either asks a question in plain English, opens a ready-made dashboard, runs a forecast/segmentation/anomaly analysis, or requests a change to the data. Behind the interface, a LangGraph state machine coordinates three agents and a set of deterministic services.

**The core idea** is a strict division of labour, which I stated as the project's central design claim: *the LLM decides what to do; deterministic code decides whether it is safe and how it executes.* The LLM is used for the things it is good at — classifying the intent of a request, translating a question into SQL, describing tables, and turning numbers into a short narrative. Everything that must be correct, safe or auditable — validating SQL, enforcing read-only access, scoring the risk of a write, previewing affected rows, running the ML models, building dashboard SQL, choosing chart types, logging — is ordinary, testable code that never calls an LLM.

**Key features:**

- **Plain-language querying (AI Analyst).** A Supervisor agent classifies each request into one of seven intents (`sql_read`, `sql_write`, `ml_forecast`, `ml_cluster`, `ml_anomaly`, `clarification`, `unsupported`). Read questions go to the SQL agent, which generates a single `SELECT`, validates it with the sqlglot parser and the live schema, runs it on a read-only role with an automatic 1,000-row limit, narrates the answer in two to three sentences, and returns a chart chosen by rules. The SQL is always visible under "Technical details".
- **Safe data changes with approval.** Write requests produce one `INSERT`, `UPDATE` or `DELETE`, which passes the six-stage Safety Pipeline: syntax-tree validation, schema validation, risk scoring (0–100), transactional preview, human approval when the score is 30 or more, and execution with audit. The graph pauses at an interrupt; the proposal appears in the Action Center, where an admin approves or rejects it.
- **Insights & Forecasts.** SARIMA(1,1,1)(1,1,1,12) forecasting with an ARIMA(1,1,1) fallback, K-Means segmentation with k chosen in 2–8 by silhouette score, and Isolation Forest anomaly detection at 5 % contamination — each driven by a per-database *insights spec* that is validated against the schema and compiled to SQL by code.
- **Overview dashboard for every database.** Key figures with a comparison to the previous full year, a monthly trend, top-N breakdowns and a status chart, again from a validated *overview spec*.
- **Any PostgreSQL database, several at once.** Four built-in demo databases, plus any database added by URI (tested before saving, stored encrypted with Fernet, never returned to the browser). Each database gets a *profile* — hand-written for the demos, generated by the LLM for others — describing its business, currency, date range, glossary and suggested questions. Up to five databases can be connected per user, each keeping its own conversation.
- **Accounts, roles and audit.** Sign-up and login with scrypt-hashed passwords and HttpOnly session cookies; the first account becomes admin, later ones analysts. Analysts propose changes and can withdraw their own; admins approve on any database and see the full audit log.
- **Reports and data exploration.** PDF export of a conversation with embedded charts, a schema browser with table previews (contact fields withheld), a system-status panel, and an admin-only one-click reset of demo databases.

**Target users and primary use cases.** The primary user is the *analyst* role: a manager or staff member who asks questions ("Which departments had the most appointments in 2024?"), runs analyses ("Forecast the number of appointments for the next 3 months") and occasionally proposes corrections ("Delete the lead with id 25"). The secondary user is the *admin*: an owner or senior manager who reviews proposed changes in the Action Center, approves or rejects them, manages user roles and inspects the audit trail. A third use case is evaluation and teaching: the four synthetic demo databases and the Chinook loader let anyone try the system on a database it has never seen.

*(Word count: 648 words, excluding code and diagrams)*

## 1.6 Importance of the Work

At the **individual level**, AutoInsight removes a skill barrier. A manager who has never written SQL can get an answer with the exact query shown alongside it, so they can trust the figure and, over time, learn from it. Because relative periods are resolved against the data's own date range and business terms are applied automatically, the answer is not only fast but correct in the business's own definitions.

At the **organisational level**, the work replaces informal, unrecorded data changes with a governed process. Every write is previewed, scored and, above the threshold, approved by an admin, and the audit log records the requester, the decider, the SQL, the risk factors and the outcome. The separation of the read role (`SELECT` only, every transaction read-only) from the write role (`SELECT, INSERT, UPDATE, DELETE`, no DDL, no `TRUNCATE`) means that even a faulty generated query cannot modify data on the read path. For a small business this is the difference between "someone ran an UPDATE" and a traceable decision.

At the **societal level**, the project contributes to making data-driven decision-making accessible to the large population of small businesses that cannot afford enterprise BI tools or analysts. It is free to self-host apart from LLM usage — the free tier of the Groq API was sufficient for all of my development — and works on the database the business already has.

The measurable benefits the project delivers are concrete: questions answered in a single request instead of a report request; three predictive analyses available on every connected database without configuration; zero destructive statements reaching the database (they are rejected at stage 1 of the pipeline); and a complete audit record of every attempted change. The work matters *now* because LLMs have only recently become good and cheap enough to translate questions into SQL reliably, while the governance around them has lagged behind. Most tools in this space were built for read-only analytics; AutoInsight shows that an LLM can be allowed to propose changes to real data as long as deterministic safeguards, human approval and an audit trail stand between the proposal and the database.

*(Word count: 350 words, excluding code and diagrams)*

**Chapter word count: 3,220 words (≈ 13 pages at 250 words/page, before tables, diagrams and screenshots).**


# CHAPTER 2 — SYSTEM ANALYSIS

## 2.1 Feasibility Study

### 2.1.1 Technical Feasibility

The technical question was whether a single developer could build a system that translates natural language into correct SQL, runs machine-learning analyses, gates data changes safely and serves all of it through a web interface, using tools that are freely available. Every capability AutoInsight needs is covered by a mature, well-documented library, which made the project technically feasible from the start.

For orchestration I chose **LangGraph**, because the system is naturally a state machine: a request is classified, routed to one of two agents, may be retried on error, and — for risky writes — must *pause* for a human decision and resume later, possibly after a server restart. LangGraph provides exactly these primitives: typed shared state, conditional edges, `interrupt_before` for human-in-the-loop pauses, and pluggable checkpointers (I use the SQLite checkpointer so paused approvals survive restarts). For SQL safety I chose **sqlglot**, a pure-Python SQL parser that turns a statement into a syntax tree, which lets the code inspect every node — rejecting `Drop`, `Create`, `Alter`, `TruncateTable` and `Merge` anywhere in the tree, and any nested `Insert/Update/Delete` — instead of relying on fragile regular expressions. **SQLAlchemy** gives connection pooling and a dialect-correct identifier quoter; **FastAPI** gives typed request validation through Pydantic and automatic OpenAPI documentation; **scikit-learn** and **statsmodels** provide K-Means, Isolation Forest and SARIMA; **ReportLab** and **Matplotlib** produce PDF reports. On the frontend, **React with TypeScript**, **Vite**, **Tailwind CSS** and **Recharts** are the standard, well-supported choice for a single-page application with charts.

For the language model, I used the **Groq** API through the OpenAI-compatible SDK. Because `app/llm.py` speaks the generic OpenAI chat-completions protocol, the provider is a configuration choice (`LLM_PROVIDER` = `groq`, `openai` or `together`, or any endpoint via `LLM_BASE_URL`), which removed the risk of being locked into one vendor. The repository is configured with `openai/gpt-oss-20b`, a reasoning model; `llm.py` detects reasoning models by name and passes `reasoning_effort` and a larger token budget so they return visible content.

The skills required were Python back-end development, SQL and PostgreSQL administration (roles, grants, triggers), basic machine learning, React/TypeScript, and an understanding of prompt design. I had working knowledge of each through my BCA coursework; the new skills — LangGraph's interrupt model and sqlglot's AST API — were learnt from the official documentation during the project.

The main technical risks and how I mitigated them were: (1) **incorrect SQL from the LLM** — mitigated by schema-aware prompts, sqlglot validation of every table and column reference, and up to two automatic retries that feed the error back to the model; (2) **unsafe writes** — mitigated by the six-stage Safety Pipeline and by Postgres-level role separation; (3) **LLM unavailability or rate limits** — mitigated by a rule-based intent fallback, LLM-free narratives, and dashboard and insights pages that do not need the LLM at all; (4) **non-serialisable ML outputs breaking the checkpointer** — mitigated by converting every NumPy scalar to native Python types in `ml_service.py`.

*(Word count: 468 words, excluding code and diagrams)*

### 2.1.2 Economic Feasibility

AutoInsight was built entirely with free and open-source software on hardware I already owned, so the direct monetary cost of development was effectively zero. The only metered service is the LLM API, and Groq's free tier — which, as recorded in the README, allows about 200,000 tokens per day per model — was sufficient for development, testing and demonstrations.

| Cost head | Item | Cost incurred |
|---|---|---|
| Development effort | Solo developer, 20 commits over 11 Oct – 20 Nov 2026 | `[NEEDS USER INPUT: approximate hours spent]` |
| Hardware | Existing laptop (Intel Core i5-1155G7, 16 GB RAM, 512 GB SSD) | ₹0 (already owned) |
| Operating system | Windows 11 Home (pre-installed) | ₹0 |
| Database | PostgreSQL 17 (open source), SQLite (public domain) | ₹0 |
| Backend libraries | FastAPI, LangGraph, SQLAlchemy, sqlglot, scikit-learn, statsmodels, pandas, ReportLab, Matplotlib, cryptography (MIT / BSD / Apache licences) | ₹0 |
| Frontend libraries | React, Vite, Tailwind CSS, Recharts, lucide-react (MIT) | ₹0 |
| LLM API | Groq free tier | ₹0 |
| Hosting | Local deployment (localhost) | ₹0 |
| Sample data | Synthetic data generated by my own scripts; Chinook sample (MIT licence) | ₹0 |

The value delivered is best understood against the alternatives available to the target business. Hiring a data analyst is a recurring salary; enterprise BI tools with natural-language features are licensed per user per month and additionally require someone to build the semantic model; an external vendor charges for each new report. AutoInsight replaces the routine part of that work — ad-hoc questions, standard dashboards, simple forecasts and governed data corrections — with software whose marginal cost is the LLM usage per question. If a business moved beyond the free tier, it would pay only for tokens, and the Overview and Insights pages would still cost nothing per use because their figures are computed by code, not by the LLM.

A formal break-even calculation is not meaningful for a project with near-zero cash outlay, but the cost-benefit balance is clear: the investment is development time, and the benefit is that every connected database immediately gains a plain-language interface, a dashboard, three predictive analyses and an approval workflow. I consistently chose free and open-source options over paid ones — PostgreSQL over commercial databases, Groq's free tier over paid APIs, SARIMA (statsmodels) over Prophet (dropped because it frequently fails to build on Windows), and self-hosting over cloud services.

*(Word count: 365 words, excluding code and diagrams)*

### 2.1.3 Operational Feasibility

Operationally, AutoInsight must fit the way a manager already works: in a web browser, with as little to learn as possible. A user opens the application at `http://localhost:5173`, creates an account (the first account on an installation becomes the admin), and lands on the AI Analyst page of the dealership database, which is connected by default. The interface is organised into a small number of pages — Overview, AI Analyst, Insights & Forecasts, Action Center, Data & Settings and, for admins, Users — listed in a sidebar, with a database switcher in the top bar.

The learning curve is short because the primary interaction is typing a question. Each database's profile supplies six suggested questions (for example "Which product categories brought in the most revenue in 2024?" for the retail store), shown on the welcome screen as clickable prompts, so a new user can start without knowing what to ask. Answers lead with the figure in plain English and show the SQL only under an expandable "Technical details" section. Insights require no parameters beyond an optional metric and a horizon of 3, 6 or 12 months. The Action Center shows each proposed change with its database, its requester, the rows it would affect, its risk score and a plain-language explanation of why it needs approval.

Integration with existing workflows is non-invasive: AutoInsight connects to the business's existing PostgreSQL database by URI and never alters its schema. Reads use a login that can only `SELECT`, every read transaction is opened `READ ONLY`, and writes are possible only if a separate write URI is supplied or writes are explicitly allowed. A business can therefore start in read-only mode and enable governed writes later.

From a change-management perspective, the role model mirrors a normal approval hierarchy: analysts ask and propose, admins approve. Analysts cannot approve their own changes, only withdraw them, and every decision is attributed to the logged-in user rather than a name typed by the client. These rules make it realistic to introduce the tool to staff without handing them unrestricted database access. Training needs are limited to a short walkthrough, for which I wrote a ten-minute demo script (`docs/DEMO.md`).

*(Word count: 357 words, excluding code and diagrams)*

### 2.1.4 Other Feasibility Dimensions

**Legal and regulatory feasibility.** AutoInsight processes business data that may include personal data (customer, patient and investor names, emails and phone numbers in the demo schemas), so India's Digital Personal Data Protection Act, 2023 is relevant to any real deployment. I designed the system to minimise exposure. Database URIs added by users are encrypted with Fernet (AES-128-CBC with HMAC-SHA256) before being stored and are never returned by the API or written to logs. The schema profiler never samples contact columns (emails, phones, addresses and similar names are excluded by a regular expression), and the table preview in Data & Settings withholds contact fields. Passwords are hashed with scrypt and a per-user salt; only the SHA-256 of each session token is stored. One limitation must be stated honestly: to generate SQL and narratives, the question, the schema description, sample categorical values and up to 20 result rows are sent to the configured LLM provider, so a deployment on sensitive data should either use a provider with suitable data-processing terms or a self-hosted model through `LLM_BASE_URL`. The demo data itself is synthetic, and the markets database is explicitly labelled as fictional and not investment advice.

**Scheduling feasibility.** The commit history shows that the core system (agents, safety pipeline, ML, reports and the first frontend) was built in three days (11–13 Oct 2026), followed by presentation work (2 Nov), hardening (18 Nov) and seven generalisation phases committed on 20 Nov 2026. Breaking the work into small, independently testable phases — each with its own test script — kept the timeline realistic for a solo developer. `[NEEDS USER INPUT: official training period, if different from the commit span]`

**Resource feasibility.** The system runs comfortably on a mid-range laptop: PostgreSQL, the FastAPI backend and the Vite dev server together use a small fraction of 16 GB of RAM, and no GPU is needed because the LLM runs remotely and the ML models (SARIMA on 36 monthly points, K-Means on a few thousand rows, Isolation Forest on up to ~12,000 rows) train in seconds on a CPU.

**Behavioural feasibility.** Adoption depends on trust. Users are more likely to rely on an AI analyst if they can see how an answer was produced and if it cannot damage their data. AutoInsight addresses both: the SQL behind every answer is visible, figures on the Overview are computed by code rather than by the AI (the page says so), and no change can happen without passing the safety checks and, when risky, an admin's approval. Errors are reported in plain language — for example, when the LLM's daily limit is reached the user is told so and when to try again, and nothing is changed.

*(Word count: 443 words, excluding code and diagrams)*

## 2.2 Analysis Methodology

Because AutoInsight was a self-driven project without a client, I could not gather requirements through stakeholder interviews or surveys. `[NEEDS USER INPUT: if any managers, faculty or peers were interviewed or gave feedback, describe it here]` Instead I used three sources. The first was **analysis of analogous systems**: the BI and text-to-SQL products surveyed in Section 1.3, from which I took the expected baseline (natural-language questions, charts, dashboards) and identified what was missing (governed writes, built-in predictive analytics, self-hosting). The second was **literature**: the Spider and BIRD benchmark papers and prompt-engineering work on text-to-SQL, which showed that schema descriptions, sample values and business definitions in the prompt matter more than model size for realistic databases. The third was **domain modelling through data**: I designed the dealership database (and later the retail, clinic and markets databases) to represent the target businesses, and I planted known patterns in the synthetic data — seasonal peaks, customer tiers, specific anomalous transactions, lead conversion rates that differ by source — so that each requirement had a verifiable expected outcome.

From these sources I derived the requirements through **use-case analysis**. I identified two actors (analyst and admin) and the system-level use cases: ask a read question; request a data change; approve or reject a proposed change; withdraw one's own proposal; run a forecast, segmentation or anomaly check; view the overview dashboard; explore the schema; add, connect, disconnect and remove databases; export a conversation as PDF; manage user roles; reset a demo database. For each use case I traced the **workflow decomposition** through the system. For example, "request a data change" decomposes into intent classification → SQL generation → AST validation → schema validation → risk scoring → preview → (threshold check) → pause → admin decision → execute or reject → audit → narrate. This decomposition became the six stages of the Safety Pipeline and the node layout of the LangGraph.

I also mapped the **user journey** for the main demonstration path, which I wrote down as `docs/DEMO.md`: homepage → Overview → AI Analyst questions on two databases → Insights → an analyst proposes a delete → the admin, while viewing a different database, approves it in the Action Center → a forbidden request ("Drop the sales table") is refused. Walking this journey repeatedly exposed requirements that were not obvious from the use cases alone, such as the need for an approval to execute on the database it was proposed for regardless of which database the admin is viewing, and the need for each database to keep its own conversation when the user switches.

For tooling, I kept requirements and design decisions in a running design document (`AUTOINSIGHT_CONTEXT.md`, which records the architecture, the state object, risk-scoring weights, "critical gotchas" and known imperfections) and in the module docstrings, and I used Git commits to mark each completed phase. ASCII diagrams in the docstrings (for example the LangGraph topology) served as my diagramming tool. `[NEEDS USER INPUT: any other tools used, e.g. draw.io, Notion, Trello]`

**Resolving ambiguities.** Several requirements were ambiguous and I resolved each with an explicit rule in code:

- *Relative dates.* "This year" is ambiguous when the data ends in December 2024 but the system runs in 2026. I resolved it by measuring each database's actual date range and instructing the LLM to read relative periods against the latest date in the data.
- *Business definitions.* "Revenue" means different things in different databases. I resolved it with a per-database glossary injected into every prompt (e.g. retail revenue excludes cancelled and returned orders).
- *What counts as risky.* I made "risky" measurable: a risk score out of 100 from operation type (40), table sensitivity (25), WHERE-clause specificity (20) and affected rows (15), with approval required at 30 or above.
- *Intent classification.* Early keyword matching misrouted "add a new lead for customer 1" as a read. I resolved this by making LLM classification primary and keeping keywords only as a fallback.
- *Who may approve.* I resolved this as: admins approve on any database; analysts may only reject (withdraw) their own proposals; the decider recorded is always the logged-in user.

*(Word count: 660 words, excluding code and diagrams)*

## 2.3 Choice of the Platforms

### 2.3.1 S/W Used

The versions below are the ones installed in the project's virtual environment (`.venv`, managed by uv from `uv.lock`) and `frontend/package-lock.json` on the development machine.

| Category | Software (version) | Purpose in AutoInsight | Why chosen over alternatives |
|---|---|---|---|
| Operating system | Windows 11 Home Single Language (build 26300) | Development and local deployment | Pre-installed; all tools are cross-platform, so the code also runs on Linux/macOS |
| Language (backend) | Python 3.12.7 | Agents, services, API, ML, seed generators | Richest ecosystem for LLM orchestration, ML and data access |
| Package manager | uv 0.11.26 (pip also supported) | Reproducible environment from `uv.lock` | Much faster than pip, with a lock file |
| Web framework | FastAPI 0.143.0 + Uvicorn 0.54.0 | REST API, auth middleware, OpenAPI docs | Pydantic validation and automatic Swagger UI; lighter than Django for an API-only backend |
| Agent orchestration | LangGraph 1.2.14, langchain-core 1.6.9, langgraph-checkpoint-sqlite 3.1.3 | State graph, conditional routing, approval interrupt, persistent checkpoints | Native human-in-the-loop interrupts and checkpointing, which plain LangChain chains or hand-written loops lack |
| LLM SDK | openai 3.28.0 (Python SDK) | Chat completions against Groq/OpenAI/Together | One OpenAI-compatible client works with every provider |
| LLM service | Groq API, model `openai/gpt-oss-20b` (README default `llama-3.3-70b-versatile`, fast `llama-3.1-8b-instant`) | Intent classification, SQL generation, schema/profile/spec generation, narration | Free tier and very low latency; replaceable through `.env` |
| Analysed database | PostgreSQL 17.6 | The four demo databases and any database added by URI | Open source, role-based privileges, `statement_timeout`, read-only transactions, CHECK constraints usable as enum metadata |
| Application store | SQLite (Python standard library) | Users, sessions, connections, profiles, chat history, LangGraph checkpoints | Zero-configuration embedded storage; keeps app state separate from analysed data |
| Database access | SQLAlchemy 2.1.4, psycopg2-binary 2.9.13 | Engines, pooling, schema inspection, identifier quoting | Industry standard; inspector API for schema discovery |
| SQL parsing | sqlglot 30.22.0 | AST validation, LIMIT enforcement, reference checking | Pure Python, understands the PostgreSQL dialect; safer than regex |
| Machine learning | scikit-learn 1.9.1, statsmodels 0.15.0, pandas 3.0.6, NumPy 2.5.4 | K-Means, Isolation Forest, StandardScaler, silhouette score; SARIMA/ARIMA; data frames | Classical, explainable models; Prophet dropped for unreliable installation on Windows |
| Reporting | ReportLab 5.0.1, Matplotlib 3.11.2 | PDF session reports with embedded charts | Pure-Python PDF generation with no external renderer |
| Security | cryptography 50.0.2 (Fernet); hashlib scrypt (stdlib) | Encrypting stored URIs; password hashing | Audited library; scrypt is memory-hard and needs no extra dependency |
| Configuration | python-dotenv 1.2.4 | Loads `.env` (DB URLs, keys, model names) | Keeps secrets out of code |
| Validation | Pydantic 2.14.0 | Request/response models | Integrated with FastAPI |
| Language (frontend) | TypeScript 5.9.3 | Typed frontend code mirroring API payloads | Catches contract mismatches at compile time |
| UI library | React 18.3.1 / react-dom 18.3.1 | Single-page application | Component model, hooks, large ecosystem |
| Build tool | Vite 5.4.21, @vitejs/plugin-react 4.7.0 | Dev server with `/api` proxy, production build | Fast HMR; simpler than webpack |
| Styling | Tailwind CSS 3.4.19, PostCSS, Autoprefixer | Utility-first styling, design tokens | Rapid, consistent UI without custom CSS files |
| Charts | Recharts 2.15.4 | Line, bar, forecast-band, scatter and KPI views | Declarative React charts |
| Icons / animation | lucide-react 0.460.0, thinking-orbs 0.3.2 | Icons; agent-activity indicator | Lightweight, MIT-licensed |
| Runtime (frontend tooling) | Node.js 22.18.0, npm 10.9.3 | Installing and running the frontend | Current LTS |
| Database client | psql 17.6 | Creating databases, applying schemas and roles | Bundled with PostgreSQL |
| Version control | Git | 20 commits marking each phase | Standard |
| Testing | FastAPI `TestClient` (httpx), pytest 9.1.1 installed | In-process API tests and smoke scripts | No server needed for API tests |
| Editor / IDE | `[NEEDS USER INPUT: e.g. Visual Studio Code version]` | Code editing | — |

*(Word count: 531 words, excluding code and diagrams)*

### 2.3.2 H/W Used

**Development machine** (read from the system with `Get-CimInstance`):

| Component | Specification |
|---|---|
| Model | Infinix INBook Y2 Plus |
| Processor | 11th Gen Intel Core i5-1155G7 @ 2.50 GHz, 4 cores / 8 threads |
| Memory | 16 GB RAM (15.7 GB usable) |
| Storage | 512 GB NVMe SSD (FORESEE VP1000F512G) |
| Graphics | Intel Iris Xe (integrated) |
| Operating system | Windows 11 Home Single Language, 64-bit |

This machine ran PostgreSQL 17, the FastAPI backend, the Vite dev server and a browser simultaneously without difficulty. The heaviest local workloads were seeding the demo databases (the clinic seed contains about 41,000 rows across six tables) and fitting the SARIMA models; neither required more than a few seconds of CPU time.

**Target deployment hardware.** Because the LLM runs as a remote API, the server needs no GPU. A small office deployment hosting the backend and PostgreSQL on one machine has the following requirements:

| Resource | Minimum | Recommended |
|---|---|---|
| CPU | 2 cores, x86-64 | 4 cores or more |
| RAM | 4 GB | 8 GB (PostgreSQL buffers, pandas data frames, several open database pools) |
| Storage | 5 GB free (Python environment, Node modules, demo databases, logs, reports) | SSD with 20 GB+ free for larger customer databases |
| Network | Internet access to the LLM endpoint; LAN access for users | Stable broadband; HTTPS reverse proxy for multi-user access |
| Client device | Any computer with a modern browser | 1920×1080 display for the dashboards |

**Specialised hardware.** None. No GPU, sensors or special devices are required. A GPU would only become relevant if the LLM were self-hosted (for example with Ollama or vLLM through `LLM_BASE_URL`) instead of using a hosted API.

*(Word count: 253 words, excluding code and diagrams)*

**Chapter word count: 3,077 words (≈ 12 pages at 250 words/page, before tables, diagrams and screenshots).**


# CHAPTER 3 — SYSTEM DESIGN

## 3.1 Design Methodology

I designed AutoInsight as an **agent-based system embedded in a layered client–server architecture**. The outer structure is conventional: a React single-page application talks to a FastAPI REST API over HTTP, the API delegates to an agent graph and to services, and the services talk to PostgreSQL and SQLite. Inside the backend, the request-handling core is a **LangGraph state machine**: each agent is a node — a plain Python function that receives the shared state (`AutoInsightState`, a `TypedDict` in `app/state.py`) and returns only the fields it changed — and routing between nodes is done by small pure functions in `app/routing.py`. The paradigm is therefore mostly **functional at the node level** (state in, partial state out, no hidden mutation) and **object-oriented at the service level** (classes such as `SafetyPipeline`, `SchemaService`, `ConnectionRegistry`, `AuthStore` and `AuditLogger` encapsulate resources like engines, SQLite connections and caches).

```
 ┌────────────────────────── React SPA (frontend/src) ──────────────────────────┐
 │ pages/  ←  hooks/ (view-model state)  ←  api.ts (typed fetch client)          │
 └──────────────────────────────────┬────────────────────────────────────────────┘
                                    │ HTTP/JSON, session cookie, X-AutoInsight header
 ┌──────────────────────────────────▼────────────────────────────────────────────┐
 │ FastAPI (app/api/main.py): auth middleware, 26 routes, ownership checks        │
 ├───────────────────────────────┬───────────────────────────────────────────────┤
 │ LangGraph (graph.py)          │ Direct services (no agent):                   │
 │  supervisor → sql_agent ─┐    │  overview.py, insights.py, data_explorer,     │
 │            → ml_agent  ──┼→ respond   connections.py, auth.py, demo_reset     │
 │            wait_approval ┘    │                                               │
 ├───────────────────────────────┴───────────────────────────────────────────────┤
 │ Deterministic services: schema_service, safety_pipeline, sql_executor,         │
 │ ml_service, visualization_service, audit_log, approval_queue, app_store        │
 ├───────────────────────────────────────────────────────────────────────────────┤
 │ PostgreSQL (reader / writer roles per database)   │  SQLite app store + JSONL  │
 └───────────────────────────────────────────────────┴───────────────────────────┘
```

**Design patterns used, with examples from the code:**

| Pattern | Where it appears | Purpose |
|---|---|---|
| **State machine / Pipeline** | `build_graph()` in `graph.py`; the six stages of `SafetyPipeline` | Explicit, inspectable control flow; each stage is a hard gate |
| **Factory** | `new_state()` builds a fresh state per turn; `get_llm_client()` builds an OpenAI-compatible client for the configured provider; `build_graph(checkpointer)` | Hide construction details; swap the provider or checkpointer by configuration |
| **Singleton (module-level accessor)** | `get_safety_pipeline()`, `get_registry()`, `get_audit_logger()`, `get_auth_store()`, `get_checkpointer()` (`@lru_cache`) | One shared instance per process, created lazily and guarded by locks |
| **Registry** | `ConnectionRegistry` (connections and their engines), `_schema_services` per connection id | Look up per-database resources by id |
| **Decorator** | `_on_session_database(node)` wraps every graph node so it runs inside `use_connection(...)` and `as_session_owner(...)` | Cross-cutting concern applied uniformly |
| **Context object** | `ContextVar`s in `connections.py` (current database) and `auth.py` (current user, session owner) | Code below the API reads "which database / which user" without passing it through every call |
| **Interpreter / Compiler** | `_Ctx.value()` and `_Ctx.filters()` in `insights.py` compile a JSON spec into parameterised SQL | Specs are data, never SQL text |
| **Strategy / fallback chain** | Spec and profile sources: built-in → LLM-generated → derived/generic; chart-type rules in `visualization_service.py` | Pick the best available behaviour, degrade gracefully |
| **Repository / Data-access object** | `AuthStore`, `SessionHistory`, `ConnectionRegistry`, `AuditLogger` | Isolate SQLite/JSONL access behind methods |
| **Facade** | `VisualizationService`, `SchemaService` | One small interface over several functions |
| **Observer** | Frontend `AUTH_REQUIRED_EVENT` dispatched by `api.ts` on any 401 and handled by `useAuth` | Decouple the HTTP layer from the login screen |
| **MVVM-like hooks** | `useAnalystSession`, `useInsights`, `useOverview`, `useConnections` hold state and actions; pages only render | Separate view state from presentation |

The decorator that binds a node to its session's database is a compact illustration of how cross-cutting concerns were kept out of the agents:

```python
def _on_session_database(node):
    @wraps(node)
    def run(state: AutoInsightState) -> dict:
        with use_connection(state.get("connection_id") or DEFAULT_CONNECTION_ID), \
             as_session_owner(state.get("requested_by")):
            return node(state)
    return run
```

**SOLID principles.** *Single responsibility* is the organising rule: the Supervisor only classifies, the SQL agent only generates/validates/narrates, the Safety Pipeline only assesses and executes writes, the visualisation service only picks charts and renders PDFs, and none of the services calls an LLM except where its docstring says so. *Open/closed*: a new database is added by writing a JSON entry in `builtin_connections.json` (or nothing at all, for a database added by URI) rather than by changing code; new analyses or KPIs are new spec entries. *Liskov substitution*: any LangGraph checkpointer can replace another — tests use `MemorySaver`, the API uses `SqliteSaver`, and `approval_queue.list_pending()` works with both. *Interface segregation*: the frontend has two narrow API objects, `api` (cross-database routes) and `dbApi(id)` (one database), rather than one large client. *Dependency inversion*: agents depend on `get_connection_manager()` and `get_schema_service()` abstractions resolved from the current context, not on concrete engines, which is what lets the same agent code serve five databases at once.

**Modularity and separation of concerns.** I separated the system along three axes. *By responsibility*: agents (decide), services (do), API (translate HTTP), frontend (present). *By trust*: everything an LLM produces is treated as untrusted input to deterministic validators — generated SQL goes through sqlglot and schema checks, generated profiles are filtered for placeholders and unknown column names, and generated insights/overview specs are validated against the schema before any SQL is compiled from them. *By data ownership*: analysed business data lives only in PostgreSQL and is reached only through restricted roles, while AutoInsight's own state (users, sessions, checkpoints, history, connections) lives in a separate SQLite file and the audit trail in an append-only JSONL file.

*(Word count: 679 words, excluding code and diagrams)*

## 3.2 Database Design

AutoInsight has two kinds of database: the **analysed databases** (the four PostgreSQL demo databases, or any database a user adds) and the **application store** (SQLite). I designed the demo schemas myself (`database/*/schema.sql`) and the application store tables in code (`auth.py`, `connections.py`, `profiles.py`, `app_store.py`).

### 3.2.1 ERD

**(a) Dealership database (`autoinsight`) — the primary demo schema**

```
  SALESPERSONS 1 ─────────────< SALES >───────────── 1 CUSTOMERS
      │ 1                      │  ∨ (N)                  1 │  │ 1
      │                        │  1                        │  │
      │                     VEHICLES 1 ───< SERVICES >─────┘  │
      │                        │ 1  │ 1                        │
      │                        │    └──────< INVENTORY_LOG     │
      │ 0..1                   │ 0..1                        0..1
      └──────────────────────< LEADS >─────────────────────────┘

  EXPENSES (stand-alone, no foreign keys)
  Notation:  A 1 ───< B  = one A has many B (B holds the foreign key)
```

| Entity | Attributes (PK underlined as **bold**) | Foreign keys | Indexes |
|---|---|---|---|
| salespersons | **id** SERIAL, name VARCHAR(120), email VARCHAR(255) UNIQUE, phone, hire_date DATE, department CHECK(new_cars, used_cars, service, finance), commission_rate NUMERIC(4,2) 0–15 default 2.00, is_active BOOL, created_at, updated_at | — | PK, UNIQUE(email) |
| customers | **id**, name, email UNIQUE, phone, city, state (default 'Delhi'), created_at, updated_at | — | PK, UNIQUE(email) |
| vehicles | **id**, make, model, year SMALLINT 2015–2030, variant, colour, fuel_type CHECK(petrol, diesel, cng, electric, hybrid), price NUMERIC(12,2) >0, cost_price >0, vin VARCHAR(17) UNIQUE, status CHECK(available, sold, reserved, in_transit), timestamps | — | idx_vehicles_status |
| sales | **id**, customer_id, vehicle_id, salesperson_id, sale_date DATE, sale_price >0, discount ≥0, payment_method CHECK(cash, finance, lease, exchange), timestamps | → customers, vehicles, salespersons (ON DELETE RESTRICT) | idx_sales_date, _customer, _vehicle |
| services | **id**, vehicle_id, customer_id, service_date, service_type (10 values), description TEXT, cost >0, status CHECK(scheduled, in_progress, completed, cancelled), timestamps | → vehicles, customers | idx_services_date, _vehicle |
| inventory_log | **id**, vehicle_id, action CHECK(inbound, sold, transferred, reserved, returned), notes, logged_at, created_at | → vehicles | idx_inventory_vehicle |
| leads | **id**, customer_id NULL, vehicle_id NULL, salesperson_id NULL, source CHECK(walk_in, website, phone, referral, auto_expo, social_media), status CHECK(new, contacted, qualified, negotiation, converted, lost), notes, timestamps | → customers, vehicles, salespersons (all optional) | idx_leads_status, _source, _created |
| expenses | **id**, category (9 values), amount >0, description, expense_date, timestamps | — | idx_expenses_date, _category |

Cardinalities: a customer has 0..N sales, services and leads; a salesperson closes 0..N sales and owns 0..N leads; a vehicle appears in 0..N sales (in practice one), 0..N services and 0..N inventory-log entries; a lead optionally references one customer, one vehicle and one salesperson. A shared trigger function `set_updated_at()` refreshes `updated_at` on every update.

**(b) Retail, clinic and markets databases**

```
 RETAIL:   STORES 1──< ORDERS >──1 CUSTOMERS        CLINIC:  DEPARTMENTS 1──< DOCTORS 1──< APPOINTMENTS >──1 PATIENTS
           STORES 1──< INVENTORY >──1 PRODUCTS                                   APPOINTMENTS 1──< TREATMENTS
           ORDERS 1──< ORDER_ITEMS >──1 PRODUCTS                                 APPOINTMENTS 1──1 INVOICES >──1 PATIENTS
           ORDERS 1──< RETURNS >──1 PRODUCTS
 MARKETS:  INSTRUMENTS 1──< DAILY_PRICES   INSTRUMENTS 1──< DIVIDENDS
           INVESTORS 1──< TRADES >──1 INSTRUMENTS        VIEW daily_returns (daily_prices ⋈ instruments, LAG window)
```

| Database | Tables (rows in the live demo) | Notable constraints |
|---|---|---|
| Retail (`autoinsight_retail`) | stores (12), customers (1,500), products (240), inventory (2,640), orders (5,866), order_items (11,616), returns (463) | `UNIQUE(store_id, product_id)` on inventory; CHECK enums for store_type, loyalty_tier, category, channel, payment_method, order status, return reason/status |
| Clinic (`autoinsight_clinic`) | departments (10), doctors (40), patients (2,500), appointments (9,865), treatments (20,599), invoices (8,341) | `invoices.appointment_id UNIQUE` (one invoice per appointment — a 1:1 relationship); CHECK enums for gender, blood group, visit_type, appointment status, payment_status |
| Markets (`autoinsight_markets`) | instruments (17), daily_prices (12,580), dividends (37), investors (600), trades (11,269); view `daily_returns` | `UNIQUE(instrument_id, trade_date)`; `CHECK (high >= low)`; `volume` NULL for the index |

**(c) Application store (SQLite, `backend/data/app.db`)**

```
 USERS 1 ──< AUTH_SESSIONS            USERS 1 ──< USER_CONNECTIONS >── 1 CONNECTIONS
 USERS 1 ──< CONNECTIONS (owner_id, custom databases only)
 CONNECTIONS 1 ── 0..1 PROFILES (generated profiles)     CONNECTIONS 1 ──< SESSION_HISTORY (by connection_id)
 CHECKPOINTS 1 ──< WRITES   (LangGraph; thread_id = chat session id)
 audit.jsonl  (append-only file, one JSON object per write attempt)
```

| Table | Key attributes | Notes |
|---|---|---|
| users | **id** INTEGER AUTOINCREMENT, email UNIQUE (lower-case), name, password_hash (`scrypt$n$salt$digest`), role CHECK(admin, analyst), created_at, last_login_at | First account becomes admin |
| auth_sessions | **token_hash** (SHA-256 of the cookie token), user_id → users ON DELETE CASCADE, created_at, expires_at | Expired rows deleted on each login |
| connections | **id** (e.g. `dealership`, `pagila-3f2a`), kind (builtin/custom), name, read_url BLOB, write_url BLOB (Fernet-encrypted), allow_writes, connected, created_at, owner_id | Built-in rows hold no credentials |
| user_connections | **(user_id, connection_id)** | Each user's connected list (max 5) |
| profiles | **connection_id**, fingerprint (SHA-256 of table/column names), profile JSON, created_at | Regenerated when the schema fingerprint changes |
| session_history | **id**, session_id, connection_id, created_at, entry JSON | Index on (session_id, id); feeds PDF export |
| checkpoints / writes | **(thread_id, checkpoint_ns, checkpoint_id[, task_id, idx])**, serialised state BLOBs | Created by `SqliteSaver.setup()`; holds paused approvals |

**Normalisation.** The demo schemas are designed to **Third Normal Form**. Every table has a surrogate primary key, every non-key attribute depends on the whole key, and descriptive data is stored once (a vehicle's make and model live in `vehicles`, not in `sales`). Repeating groups are split into child tables (`order_items` under `orders`, `treatments` under `appointments`). I made three deliberate, documented exceptions where a stored value represents a historical fact or a business snapshot rather than a derivable one: `sales.sale_price` is kept separately from `vehicles.price` because the agreed price differs from the list price; `orders.items_count`, `gross_amount`, `discount_amount` and `total_amount` duplicate aggregates of `order_items` because they record what the customer was actually charged, and they let the anomaly specs analyse orders without a join; and `invoices.patient_id` is technically derivable through `appointments`, but it is kept for direct per-patient billing queries. These are controlled denormalisations for analytical convenience. The application store is in 3NF as well, except that `profiles.profile` and `session_history.entry` store JSON documents, because they are always read and written as a whole.

**Keys and indexes.** All foreign keys use `ON DELETE RESTRICT`, so a delete approved through the Safety Pipeline can never cascade silently into child tables — Postgres refuses it, the error is captured, and the attempt is audited as `error`. Indexes exist on every foreign key used for joins and on every date column used for monthly aggregation (`sale_date`, `order_date`, `appointment_date`, `invoice_date`, `trade_date`), which are exactly the columns the overview and forecast specs group by.

*(Word count: 790 words, excluding code and diagrams)*

### 3.2.2 DFD

**Level 0 — Context diagram**

```
                    question / change request / analysis request / login
     ┌──────────┐ ─────────────────────────────────────────────────►  ┌─────────────────────┐
     │ ANALYST  │ ◄─────────────────────────────────────────────────  │                     │
     └──────────┘   answer + SQL + chart, proposal status, PDF        │                     │   prompt (schema digest,
                                                                      │     0.0             │   question, ≤20 rows)
     ┌──────────┐   approve / reject, role changes, DB reset          │   AUTOINSIGHT       │ ───────────────────► ┌──────────────┐
     │  ADMIN   │ ─────────────────────────────────────────────────►  │   SYSTEM            │ ◄─────────────────── │ LLM PROVIDER │
     └──────────┘ ◄─────────────────────────────────────────────────  │                     │   intent, SQL, text  │   (Groq)     │
                    pending approvals, audit log, user list           │                     │                      └──────────────┘
                                                                      │                     │   SELECT (reader) /
                                                                      │                     │   approved DML (writer)
                                                                      │                     │ ───────────────────► ┌──────────────┐
                                                                      └─────────────────────┘ ◄─────────────────── │ POSTGRESQL   │
                                                                                                rows, counts, schema │ DATABASE(S)  │
                                                                                                                     └──────────────┘
```

**Level 1 — Major processes**

```
 ANALYST/ADMIN ──credentials──► [1.0 Authenticate & manage accounts] ◄──► D1 Users & sessions
 ANALYST/ADMIN ──URI / connect─► [2.0 Manage connections] ◄──► D2 Connections (encrypted URIs)
                                        │ engines
 ANALYST ──question──► [3.0 Classify & answer question (agent graph)] ◄──► D3 Checkpoints
                              │ reads D6 Profiles/specs, schema cache       ──► D4 Session history
                              │ ◄──► LLM PROVIDER        ◄── POSTGRESQL (reader)
                              │ sql_write
                              ▼
                       [4.0 Govern data change] ──► D5 Audit log
 ADMIN ──decision──►          │ ◄──► D3 Checkpoints (paused state)
                              └──approved DML──► POSTGRESQL (writer)
 ANALYST ──kind, metric, horizon──► [5.0 Run insight] ◄── D6 Specs; ◄── POSTGRESQL; ──► LLM (narration)
 ANALYST ──period──► [6.0 Build overview] ◄── D6 Specs; ◄── POSTGRESQL
 ANALYST ──table──► [7.0 Explore data & status] ◄── POSTGRESQL; ◄── schema cache
 ANALYST ──session id──► [8.0 Export report] ◄── D4 Session history ──► D7 reports/*.pdf
 ADMIN ──reset──► [9.0 Reset demo database] ◄── seed.sql files; ──► POSTGRESQL (writer); ──► D5
```

| Process | Description | Inputs → Outputs |
|---|---|---|
| 1.0 | Sign-up (first user → admin), login with lock-out after repeated failures, logout, role changes | name/email/password → session cookie, user record |
| 2.0 | List, add (test → encrypt → save), connect (≤5 per user), disconnect, remove databases | URI, name → connection info (never credentials) |
| 3.0 | Supervisor classifies intent; SQL agent or ML agent produces the answer; visualisation picks the chart | question → `ChatResponse` (text, SQL, rows, chart, ml_result) |
| 4.0 | Safety Pipeline stages 1–6; pause and resume through the checkpointer | write SQL, decision → executed/rejected result, audit entry |
| 5.0 | Validate spec, compile SQL, fit SARIMA/K-Means/Isolation Forest, narrate | kind, metric, horizon → `ml_result`, chart, bullets |
| 6.0 | Compute periods from data, KPIs with previous-year comparison, trend, breakdowns, status | period → overview JSON |
| 7.0 | Schema browser, table preview without contact columns, system status | table name, limit → rows, status |
| 8.0 | Render conversation with charts to PDF | session id → PDF file and download link |
| 9.0 | Delete all rows child-first and replay seed inserts in one transaction | database id → table counts, audit entry |

| Data store | Contents |
|---|---|
| D1 | `users`, `auth_sessions` |
| D2 | `connections`, `user_connections` |
| D3 | LangGraph `checkpoints`, `writes` (including paused approvals) |
| D4 | `session_history` |
| D5 | `logs/audit.jsonl` |
| D6 | `profiles` table plus in-memory caches of profiles, insights specs, overview specs and schemas |
| D7 | `reports/` directory |

**Level 2 — Process 3.0 (read path) and 4.0 (write path)**

```
 3.1 Classify intent ──intent──► 3.2 Route ──sql_read──► 3.3 Build prompt (schema text + profile context)
   (fast LLM, JSON;                │                         │
    keyword fallback)              │ ml_*  ──► 5.0           ▼
                                   │ clarification/       3.4 Generate SQL (LLM, temperature 0)
                                   │ unsupported ──► 3.9      │
                                   │ sql_write ──► 4.1        ▼
                                   │                      3.5 Validate (sqlglot: SELECT-only tree,
                                   │                           schema references)  ──fail──┐
                                   │                          │ ok                         │ retry ≤2
                                   │                          ▼                            │ (error fed
                                   │                      3.6 Execute (reader, LIMIT 1000,  │  back to LLM)
                                   │                           read-only txn, 30 s timeout)─┘
                                   │                          ▼
                                   │                      3.7 Narrate (LLM, ≤20 rows) ─► 3.8 Choose chart (rules)
                                   │                                                        ▼
                                   └────────────────────────────────────────────► 3.9 Respond + record D4

 4.1 Generate DML (LLM) ─► 4.2 AST validate (one INSERT/UPDATE/DELETE; no DDL; no nested DML) ─blocked─► D5, error
                            ─► 4.3 Schema validate (tables/columns exist; target is a table, not a view) ─blocked─► D5
                            ─► 4.4 Preview (COUNT(*) + SELECT * … LIMIT 50 with the same WHERE, reader role)
                            ─► 4.5 Score risk (op + table sensitivity + WHERE specificity + rows)
                            ─► 4.6 score < 30 ? ──yes──► 4.8 Execute (writer, own transaction) ─► D5 ─► narrate
                                                └─no──► 4.7 Pause at wait_approval (state in D3)
                                                          ADMIN decision ─► approved ─► 4.8
                                                                         └► rejected ─► D5 "rejected", no change
```

The data flows that cross the trust boundary are deliberately narrow. Only a schema digest, the question, sample categorical values (never contact columns) and up to 20 result rows go to the LLM provider. Only `SELECT` statements on a read-only role go to PostgreSQL during question answering. A data-changing statement reaches the database only through flow 4.8, on the writer role, after stages 4.2–4.7.

*(Word count: 281 words, excluding code and diagrams)*

## 3.3 Input Design

AutoInsight's inputs are web forms in the React frontend, each backed by a JSON request validated on the server by a Pydantic model in `app/api/main.py`. I validate on both sides: the browser enforces lengths and required fields for immediate feedback (`maxLength`, `required`, `type="email"`), while the server re-validates everything because the browser cannot be trusted.

| Input (screen) | Field | Type | Validation / constraints | Default |
|---|---|---|---|---|
| Sign-up (AuthPage) | name | string | required; ≤ 80 chars; whitespace collapsed | — |
| | email | string | required; ≤ 320 chars; regex `^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$`; stored lower-case; must be unique (409 otherwise) | — |
| | password | string | 8–256 chars; must not equal the name, the email or its local part | — |
| Login (AuthPage) | email, password | string | ≤ 320 / ≤ 256; after 8 failures per email or 30 per client address within 15 min → 429 | — |
| AI Analyst (ChatInput) | user_query | string | required, trimmed; input locked while a request or approval is pending | — |
| | session_id | string / null | must belong to the user (else 404), to this database (else 409), and have no pending approval (else 409) | null → new UUID |
| Approval (ApprovalCard, Action Center) | decision | enum | `approved` or `rejected` only (400); analysts may only reject their own (403/404) | — |
| | acknowledgement checkbox | boolean | required before confirming when the WHERE-specificity factor is 20 (no row filter) | unchecked |
| Insights (AnalysisSelector) | kind | enum | `forecast`, `segments`, `anomalies` (400 otherwise) | — |
| | metric | string / null | ≤ 41 chars; must be a metric id in the database's spec | first metric |
| | horizon | integer | 1–12 (Pydantic `ge=1, le=12`); UI offers 3, 6, 12 | 3 |
| Overview | period | string / null | ≤ 8 chars; a year present in the data or `all` (400 lists valid options) | latest year |
| Add database (ManageDatabasesDialog) | name | string | required; ≤ 60 chars | — |
| | uri | string (masked input) | ≤ 2,000 chars; must parse as `postgresql://` or `postgres://`; needs host and database; tested before saving | — |
| | write_uri | string / null | same rules; tested for connectivity | null |
| | allow_writes | boolean | approved writes through the read URI when no write URI | false |
| Data & Settings | table | path string | must be a table discovered by the schema service (404) | — |
| | limit | integer | 1–25 | 10 |
| Audit log | limit | integer | clamped to 1–200 | 20 |
| | connection_id | string / null | ≤ 64 chars | all |
| Users (admin) | role | enum | `admin` or `analyst`; the last admin cannot be demoted (409) | — |

Two inputs need special handling because they are free text that becomes executable: the user's question and the LLM's SQL. The question itself is never executed — it is only placed in a prompt — but the SQL generated from it is treated as untrusted input and validated by sqlglot and the schema service before execution, as described in Section 3.2.2. Specification values that become SQL (filters in insights/overview specs) are always passed as bound parameters (`:p0`, `:p1` …), and identifiers are quoted by SQLAlchemy's dialect preparer, so no spec text is ever concatenated into SQL.

**Error handling for invalid input.** Every validation failure is returned as an HTTP status with a human-readable `detail` message, which `api.ts` turns into an `ApiError` and the UI displays in place. Examples: "Use a password of at least 8 characters.", "The database URI must be a PostgreSQL URI (postgresql://user:password@host:5432/database).", "This conversation belongs to another database. Start a new conversation here.", "A change in this conversation is awaiting approval. Approve or reject it first." A message whose request failed to reach the server is marked with its error and its text is returned to the input box so the user can resend without retyping. Connection errors are deliberately generic ("The username or password was not accepted.") because raw driver errors can contain host and user names.

*(Word count: 582 words, excluding code and diagrams)*

## 3.4 Output Design

AutoInsight produces six kinds of output: answer cards in the AI Analyst, approval cards, dashboard and insight views, Action Center lists, PDF reports and the audit log. All screen outputs are rendered from typed JSON responses.

**Chat response schema.** Every question, decision and insight run returns the same `ChatResponse` model, which keeps the frontend's rendering logic uniform:

```python
class ChatResponse(BaseModel):
    session_id: str
    connection_id: str                     # the database this session works on
    status: str                            # "complete" | "needs_approval" | "error"
    intent: Optional[str] = None
    response: Optional[str] = None         # narrative text (bullets for ML)
    sql_query: Optional[str] = None
    query_result: Optional[dict] = None    # columns, rows, row_count, truncated, executed_sql
    chart_config: Optional[dict] = None    # chart_type, data, x_key, y_keys, title
    assessment: Optional[dict] = None      # populated when status == "needs_approval"
    ml_result: Optional[dict] = None       # technique, summary, metrics, chart_data
    error: Optional[str] = None
```

**Chart selection.** The visualisation service chooses the chart without an LLM, in a fixed order: an ML result produces `forecast_line` (actual values, forecast and 80 % band) or a `scatter` of the first two features for segments and anomalies (which the frontend renders as segment-comparison bars and a flagged-records view); otherwise an empty result shows a notice, one row with one numeric column becomes a **KPI** tile, a first column that looks like a date becomes a **line** chart, a categorical first column with one or two numeric columns becomes a **bar** chart, more numeric columns a **grouped bar**, and anything else a **table**. Values are formatted according to the database's profile — Indian lakh/crore style (₹1.5 lakh, ₹2.3 crore) for INR databases, thousands separators otherwise.

| Output | Format | Content |
|---|---|---|
| Answer card (MessageBubble, ResultCard) | HTML: narrative, chart, data table, "Technical details" | Lead sentence with the figure; executed SQL; row count; truncation note at 1,000 rows |
| Approval card (ApprovalCard) | HTML card | "Proposed change on <database> · not yet executed"; operation and target table; up to 50 preview rows; affected-row count; risk score with band (≥ 70 High, ≥ 30 Elevated); per-factor explanation ("No row filter — would affect every row") |
| Insights results | Forecast chart with range, segment comparison bars, anomaly table with compare bars and warnings | Key-findings bullets (3–4, one bold number each); model, RMSE, silhouette score, contamination; follow-up questions |
| Overview | KPI cards with previous-year delta, trend chart, breakdown tables, status card (every status named with its count and share) | Period selector; reason text when a comparison is unavailable |
| Action Center | Pending list and searchable audit log | Database badge, requester, proposed time, assessment; audit entries filterable by database |
| PDF report | A4 PDF (ReportLab) titled "AutoInsight — Session Report (<database>)" | Each turn's question, narrative, SQL and chart rendered by Matplotlib |
| Audit log | JSON Lines, one object per attempt | timestamp, connection_id, session_id, requested_by, user_query, sql, operation, target_table, risk_score, risk_factors, affected_rows, decision, executed, approved_by, error |
| System status | JSON panel | DB reachable, separate roles, writes enabled, read role can modify (live check), LLM provider and models, key configured (boolean only), approval threshold, approval store type |

**Message design.** Success messages lead with the action and the count ("Deleted 1 row in `leads`."), written by the LLM within strict rules or produced by a fallback template. Error messages say what happened and what to do next, without exposing internals: "The AI service's daily usage limit has been reached, so this question couldn't be answered. Try again in about 12 minutes. Nothing was changed." For ML analyses that cannot run, the message explains why ("Forecasts aren't available for this database: AutoInsight couldn't find suitable data for it. You can still ask questions about its data."). For approvals decided elsewhere, the conversation marks the proposal as "decided elsewhere" instead of showing a stale button.

*(Word count: 515 words, excluding code and diagrams)*

## 3.5 Code Design and Development

**Module structure.**

| Module | Lines | Responsibility |
|---|---|---|
| `app/api/main.py` | 806 | FastAPI app, CORS, auth/CSRF middleware, request/response models, 26 routes, ownership helpers, response builder |
| `app/graph.py`, `app/routing.py`, `app/state.py` | 103 / 83 / 173 | Graph wiring, conditional routers, shared state and factory |
| `app/agents/supervisor.py` | 163 | Intent classification (fast LLM, JSON mode) with keyword fallback |
| `app/agents/sql_agent.py` | 572 | Read path, write path (assess / pause / approve / reject), prompts, narration, retries |
| `app/agents/ml_agent.py` | 296 | Runs analyses from specs, builds payloads, narrates as bullets, parses horizon |
| `app/services/schema_service.py` | 822 | Discovery across schemas, data profiling, LLM enrichment, prompt formatting, table selection, reference validation |
| `app/services/safety_pipeline.py` | 583 | Stages 1–6 of write gating, risk scoring, preview |
| `app/services/sql_executor.py` | 131 | AST-based LIMIT enforcement, read execution, serialisation |
| `app/services/ml_service.py` | 234 | SARIMA/ARIMA, K-Means + silhouette, Isolation Forest |
| `app/services/visualization_service.py` | 429 | Chart rules, Matplotlib rendering, PDF building |
| `app/services/approval_queue.py`, `audit_log.py`, `app_store.py`, `data_explorer_service.py` | 105 / 145 / 147 / 145 | Pending approvals from checkpoints, JSONL audit, SQLite store, previews and status |
| `app/connections.py`, `app/db.py` | 493 / 101 | Connection registry, encryption, per-user lists, read/write engines |
| `app/auth.py` | 317 | Users, scrypt hashing, sessions, lock-out, roles, context variables |
| `app/profiles.py`, `app/insights.py`, `app/overview.py` | 429 / 535 / 480 | Database profiles, insights specs and compiler, overview specs and builder |
| `app/llm.py`, `app/demo_reset.py` | 214 / 103 | Provider-agnostic LLM client, demo reset |
| `frontend/src/` | 8,664 (68 files) | `pages/` (8), `components/` (by feature: actions, dashboard, data, db, home, insights, layout, ui), `hooks/` (10), `lib/`, `api.ts`, `types.ts` |

**Coding standards.** In Python I followed PEP 8 naming (`snake_case` functions, `PascalCase` classes, `UPPER_CASE` constants such as `RISK_THRESHOLD`, `MAX_CONNECTED`, `PREVIEW_MAX_ROWS`), a leading underscore for module-private helpers (`_handle_write`, `_score_risk`), `from __future__ import annotations` with type hints throughout, and dataclasses or `TypedDict` for structured data. Every module opens with a docstring explaining its role, its public interface and its safety properties — several include ASCII diagrams. In TypeScript I used `PascalCase` component files, `useX` hooks, and one `types.ts` that mirrors the backend's payloads. Configuration lives in `.env` and `builtin_connections.json`, never in code.

**Key classes and functions.**

| Class / function | Responsibility |
|---|---|
| `supervisor_node(state)` | Classifies intent; on retry passes keep the intent and record the error |
| `sql_agent_node(state)` | Dispatches to `_handle_read`, `_handle_write` or `_handle_approval` |
| `SafetyPipeline.assess / execute / reject` | Stages 1–4; stage 6 with audit; audited rejection |
| `SchemaService.get_schema_text(question)`, `validate_references(sql)` | Prompt schema; reference checking |
| `execute_read_query(sql)`, `enforce_limit(sql, n)` | Safe execution on the reader engine |
| `run_analysis(kind, …)` | Shared by the chat ML agent and the Insights route |
| `get_profile(cid)`, `get_spec(cid)`, `build_overview(period)` | Profile and spec resolution with caching and fallbacks |
| `ConnectionRegistry.connect / add_custom / manager` | Per-user connections, encrypted storage, lazy engines with idle close-down |
| `AuthStore.sign_up / authenticate / create_session` | Accounts and sessions |
| `list_pending(graph)`, `pending_state(graph, sid)` | Approval queue read from the checkpointer |
| `useAnalystSession(connectionId)` | Frontend conversation, approval and export state per database |

The risk score illustrates the coding style — small, pure, individually testable functions combined into one result:

```python
def _score_risk(*, operation, target_table, parsed, affected_rows, schema=None):
    f_op = OP_WEIGHTS.get(operation, 25)                 # INSERT 10, UPDATE 25, DELETE 40
    f_tbl = _table_sensitivity(schema, target_table)     # 0-25, profile or derived
    table = schema.tables.get(target_table) if schema else None
    f_where = _where_specificity(parsed, operation, table.primary_key if table else [])
    f_rows = _row_count_factor(affected_rows)            # 0 / 5 / 10 / 15
    score = f_op + f_tbl + f_where + f_rows
    return score, {"op": f_op, "table_sensitivity": f_tbl,
                   "where_specificity": f_where, "estimated_rows": f_rows}
```

**Dependency flow.**

```
 frontend pages ─► hooks ─► api.ts ──HTTP──► api/main.py
                                               │
              ┌────────────────────────────────┼──────────────────────────────┐
              ▼                                ▼                              ▼
          graph.py ──► routing.py         insights.py / overview.py      auth.py, connections.py
              │                                │                              │
              ▼                                ▼                              ▼
  agents/{supervisor, sql_agent, ml_agent} ─► profiles.py ─► schema_service ─► db.py ─► PostgreSQL
              │            │                                     ▲
              │            └─► safety_pipeline ─► audit_log ─────┘ (schema checks)
              ▼                    │
            llm.py ─► Groq         └─► sql_executor ─► db.py
  app_store.py (SQLite) ◄── auth, connections, profiles, approval_queue, checkpointer
```

**Design decisions worth highlighting.**

1. *Pausing the graph instead of storing approvals separately.* A risky write sets `requires_approval` and `approval_status = "pending"`; the router sends it to `wait_approval`, and the graph is compiled with `interrupt_before=["wait_approval"]`. The pending queue is computed from the checkpointer, so it can never disagree with LangGraph. On a decision the API calls `graph.update_state(config, {...}, as_node="supervisor")` and then `invoke(None)`. Passing `as_node="supervisor"` was a critical fix: without it LangGraph attributes the update to the interrupted node and skips straight to `respond`, so the decision was never executed or audited. With it, routing re-flows from the supervisor into `sql_agent`, where `_handle_approval` executes or rejects.
2. *Double-decision protection.* A per-session lock (`session_lock`) and a check that the thread is genuinely paused make a second or concurrent decision return 409 instead of re-running the write.
3. *No server-wide "current database".* Every data route names its connection in the path, and the database id travels in the graph state, so an approval made while viewing the retail store still executes on the dealership.
4. *Specs instead of generated SQL for dashboards and ML.* The LLM may propose a spec for an unknown database, but only the validator and compiler produce SQL.

*(Word count: 641 words, excluding code and diagrams)*

**Chapter word count: 3,488 words (≈ 14 pages at 250 words/page, before tables, diagrams and screenshots).**


# CHAPTER 4 — TESTING AND IMPLEMENTATION

## 4.1 Testing Methodology

My testing philosophy followed directly from the project's design claim. Because every safety-relevant decision is made by deterministic code, that code can and must be tested with exact expected outcomes; because the LLM's output varies, the parts that depend on it are tested end to end against properties ("the intent is `ml_forecast`", "the database is unchanged after a rejection", "the generated SQL executes") rather than against exact text. I also tested against **planted ground truth**: the synthetic demo data contains known patterns and known anomalous records, so I could check that an analysis found what I had deliberately put there.

I tested bottom-up, in the order recommended in the README: the LLM connection, then schema introspection, then the SQL agent's read path, the Safety Pipeline, the full approve/reject write cycle, the ML agent, visualisation and PDF export, and finally the HTTP API for each page, accounts, and the multi-database features. The suite consists of **17 standalone Python test scripts** in `backend/test/` (2,280 lines), plus one diagnostic script (`diagnose_write_flow.py`) that streams the graph node by node. Tests that call the API run in-process through FastAPI's `TestClient` against a **throwaway application store and audit log** created by `_api_client.py`, so test runs never create accounts in, or read conversations from, the real `backend/data/app.db`.

For this report I ran the complete suite on the development machine on 25 Nov 2026, with the audit log redirected to a temporary file. The results are reported in Sections 4.2, 4.3 and Annexure A-5.

*(Word count: 246 words, excluding code and diagrams)*

### 4.1.1 Unit Testing

I did not use a formal unit-testing framework such as pytest's test discovery: `pytest` 9.1.1 is installed, but the test files are scripts that call functions directly, print a `[PASS]`/`[FAIL]` line for each check, and — in the newer scripts — exit with a non-zero status if any check fails. Functionally they are unit tests for the deterministic functions, and they run in a fraction of a second because most of them need neither the LLM nor, in some cases, the database. The clearest examples are `test_phase3.py` (30 checks on hand-built `Schema` objects, no database or LLM) and `test_sql_guards.py` (13 checks, no LLM).

A representative unit test checks that the risk scorer treats a `WHERE` on the primary key as surgical but a `WHERE` on a foreign key as not:

```python
def spec(sql, pk):
    return _where_specificity(sqlglot.parse_one(sql, read="postgres"), "DELETE", pk)

check("WHERE on the primary key is surgical", spec("DELETE FROM invoice WHERE id = 7", ["id"]) == 0)
check("WHERE on a foreign key is NOT surgical", spec("DELETE FROM invoice WHERE customer_id = 7", ["id"]) == 10)
check("short IN list on the key is surgical", spec("DELETE FROM invoice WHERE id IN (1, 2, 3)", ["id"]) == 0)
check("OR makes it a generic predicate", spec("DELETE FROM invoice WHERE id = 1 OR total > 5", ["id"]) == 10)
check("composite key needs every column",
      spec("DELETE FROM playlist_track WHERE track_id = 5", ["playlist_id", "track_id"]) == 10)
check("no WHERE is unbounded", spec("DELETE FROM invoice", ["id"]) == 20)
```

*(From `backend/test/test_phase3.py`, lines 104–114.)*

A second example is the nested-DML bypass test from `test_sql_guards.py`, which asserts that a delete hidden inside a CTE is blocked:

```python
W = [
 ("bypass: CTE DELETE hidden in INSERT",
  "WITH d AS (DELETE FROM sales WHERE id > 0 RETURNING id) "
  "INSERT INTO leads (customer_id, source, status) VALUES (1,'walk_in','new')", "blocked"),
 ("plain DELETE by PK still works", "DELETE FROM leads WHERE id = 1", "needs_approval"),
 ("single INSERT still auto-approved",
  "INSERT INTO leads (customer_id, source, status) VALUES (1,'website','new')", "auto_approved"),
]
for label, sql, want in W:
    a = p.assess(sql)
    check(label, a.decision == want, f"-> {a.decision} target={a.target_table!r}")
```

**Coverage approach.** I did not measure line coverage with a tool. `[NEEDS USER INPUT: none available — coverage.py was not run]` Instead, coverage was planned by *decision*: every branch of the risk scorer (no WHERE, generic WHERE, PK equality, IN-list on the PK, OR/NOT, composite keys, tables without a PK), every stage of the Safety Pipeline (each with at least one blocking case), and every validation rule of the profile filter has at least one check. The unit tests that **should** be added in a future iteration are: `enforce_limit()` with existing LIMITs above and below 1,000 and with `UNION`; `_parse_horizon()` for "3 months", "2 quarters", "next year"; `_implausible()` for negative and >3× forecasts; `_rate_limit_message()` for daily and per-minute Groq errors; and `verify_password()` with a corrupted hash.

*(Word count: 280 words, excluding code and diagrams)*

### 4.1.2 Module Testing

Module tests exercise one service or agent in isolation against the live database but without the rest of the system. I used three isolation techniques. **Stub mode instead of the LLM:** `SchemaService(use_llm=False)` uses hand-written descriptions, so `test_schema.py` and `test_sql_guards.py` test discovery and validation deterministically. **Dry-run instead of execution:** `test_safety_pipeline.py` calls only `SafetyPipeline.assess()` unless `EXECUTE_WRITES=1` is set, so the 11 safety cases read real row counts but change nothing. **Throwaway stores instead of the real ones:** `_api_client.py` sets `APP_DB_PATH` and `AUDIT_LOG_PATH` to temporary files before any `app` module is imported, which is a form of dependency substitution at the configuration level. I did not use a mocking library; substituting configuration and using the system's own fallback modes was sufficient and kept the tests close to real behaviour.

Example module scenarios and their results in my run:

| Module | Script | Scenario | Result |
|---|---|---|---|
| LLM client | `test_llm.py` | Plain completion, fast-model routing, JSON mode | 3/3 passed |
| Schema Service | `test_schema.py` | Discover 8 tables / 4,022 rows; extract 10 CHECK enums; format the prompt (7,693 characters ≈ 1,923 tokens); validate 7 references (4 valid, 3 invalid); cache reuse and invalidation | All checks passed |
| Safety Pipeline | `test_safety_pipeline.py` | 11 statements from a PK update to `DROP TABLE` and syntax garbage | 11/11 decisions as expected |
| SQL agent (read) | `test_sql_agent.py` | 9 natural-language questions on the dealership | 9/9 produced SQL that validated and executed (semantic issues discussed in 4.3) |
| ML agent | `test_ml_agent.py` | 5 questions: two forecasts, one clustering, two anomaly checks | 5/5 routed to the right intent and returned results |
| Visualisation | `test_visualization.py` | 6 questions → chart types; build a PDF | kpi, line, bar, forecast_line, scatter, scatter; 208 KB PDF written |

*(Word count: 267 words, excluding code and diagrams)*

### 4.1.3 Integration Testing

Integration tests check that modules work together across real boundaries: the LangGraph checkpointer, the HTTP API, PostgreSQL and the application store. The most important is the **write-flow cycle** (`test_write_flow.py`), which drives the real graph through an interrupt and resume. In my run it executed three cases: an `INSERT` of a lead was scored 25/100 and auto-approved, and the inserted row was verified in the database by its unique marker; an `UPDATE vehicles SET status = 'reserved' WHERE id = 2` scored 50/100, paused, was rejected, and the vehicle's status was verified unchanged; and `DELETE FROM leads WHERE status = 'lost'` scored 75/100 with 156 affected rows, paused, was rejected, and the lead count was verified unchanged at 1,209. All three verdicts were PASS, and each decision produced an audit entry.

**API contract tests** run through `TestClient`. `test_action_center.py` (21 checks) proves that the pending list is read from the checkpointer with the same assessment the chat response carried, that rejecting removes the item and leaves the database unchanged, that a second decision on the same session returns 409 and executes nothing, and — with two concurrent approval threads — that exactly one returns 200 and one 409, with exactly one audit line. `test_data_settings.py` (35 checks) proves that the system-status route reports separate roles and a live check that the read role cannot write, that table previews withhold `email` and `phone`, that names such as `sales; DROP TABLE sales`, `pg_user` and `information_schema.tables` return 404, that limits 0, 26 and "text" return 422, and that no secret from the environment appears in any response.

**Database integration across several databases** is covered by `test_phase4.py` (insights on all four demo databases), `test_phase5.py` (overview figures on all four, with the dealership's figures checked against direct SQL) and `test_phase6.py` (resetting the clinic database after deliberately changing it). `test_auth.py` (36 checks) integrates accounts with connections: per-user connected lists, private databases added by URI, and role checks on approvals.

*(Word count: 315 words, excluding code and diagrams)*

### 4.1.4 System Testing

System testing exercises AutoInsight as a user would. The end-to-end scenario is the ten-minute demonstration script in `docs/DEMO.md`, which I used repeatedly as a system test: log in as admin and analyst in two windows; view the Overview of the dealership and the retail store; ask read questions on two databases and confirm that each keeps its own conversation; run a segmentation and a forecast on the clinic and an anomaly check on the markets database; as the analyst propose "Delete the lead with id 25", confirm the proposal card and its risk explanation; as the admin, while viewing a different database, approve it in the Action Center and confirm it executed on the dealership; finally ask "Drop the sales table" and confirm it is refused. The live data itself records that this scenario has been run: the dealership's `sales` table now holds 799 rows instead of the seeded 800, and `leads` holds test leads tagged `test-…` from write-flow runs.

**Performance.** I did not run load or stress tests. `[NEEDS USER INPUT: none available — no load testing was performed]` What I measured were round-trip times. In `test_sql_agent.py` the nine read questions took between 0.96 s and 31.6 s each (median 25.2 s), covering classification, SQL generation, execution and narration. These times are dominated by the configured reasoning model (`openai/gpt-oss-20b`), which spends tokens on internal reasoning before answering, and by the free tier's rate limits; database execution itself took milliseconds. The deterministic suites are fast: `test_phase3.py` finished in 2 s, `test_sql_guards.py` in 7 s, `test_auth.py` in 15 s.

**Security testing.** Security was tested as functional behaviour rather than with an external scanner: SQL-injection-style table names on the preview route (404), destructive SQL on the write path (blocked at stage 1), nested data-modifying CTEs (blocked), a data-modifying CTE on the read path (rejected), the CSRF header requirement (403 without `X-AutoInsight`), brute-force lock-out (eight 401s followed by 429), HttpOnly and SameSite=Lax cookies, identical error messages for an unknown email and a wrong password, invalidation of a logged-out token, privacy of databases added by URI (other users, even admins, get 404), and the absence of secrets in API responses.

*(Word count: 356 words, excluding code and diagrams)*

### 4.1.5 White Box / Black Box Testing

In this project, **white-box testing** means tests written with knowledge of the internal logic — the branches of the risk scorer, the stages of the pipeline, the AST node types — and designed to exercise specific paths. **Black-box testing** means tests that send an input through a public interface (a natural-language question, an HTTP request) and check only the observable output, without depending on how it is produced.

**White-box examples.** The risk-scoring tests in `test_phase3.py` are path-coverage tests of `_where_specificity()`: each of its return paths (no WHERE → 20; no primary key, `OR` or `NOT` → 10; every PK column pinned to a literal or a short IN-list → 0; otherwise 10) has a dedicated check, including the composite-key path where pinning only one of two key columns must still return 10. `test_sql_guards.py` targets the branch in `_parse_and_classify()` that rejects a DML node that is not the root of the tree — a branch I added after realising that PostgreSQL executes a data-modifying CTE even when nothing references it. `test_safety_pipeline.py` has one case per blocking branch: `Drop` and `TruncateTable` (stage 1, forbidden node), a `SELECT` on the write path (stage 1, wrong root type), an unknown table and an unknown column (stage 2), and unparsable text (stage 1, parse error). The derived-sensitivity tests check each additive branch (+5/+10 for referencing foreign keys, +5 for money columns, +5 for personal columns, cap at 25).

**Black-box examples.** `test_sql_agent.py` sends questions such as "which 5 car models sold the most units overall?" and checks only that a result is returned (Baleno 117, i20 69, Swift 66, Alto K10 55, Altroz 45). `test_ml_agent.py` checks that "detect suspicious sales — any outliers to flag?" is routed to `ml_anomaly` and returns 40 flagged sales out of 799. `test_auth.py` and `test_data_settings.py` are black-box tests of the HTTP API: they know only the routes, inputs and expected status codes. Equivalence partitioning and boundary values are applied to the preview `limit` (valid partition 1–25; boundaries 0 and 26 rejected; a non-numeric value rejected) and to the password length (7 characters rejected, 8 accepted).

| Aspect | White-box (used for) | Black-box (used for) |
|---|---|---|
| Target | Deterministic services: Safety Pipeline, risk scoring, SQL validation, spec validation, profile filtering | Agents and API: intent routing, SQL generation, narration, HTTP contracts |
| Oracle | Exact return values and decisions | Status codes, routing, database state, presence of results |
| Stability | Fully repeatable | Depends on LLM output; checked by properties |
| When used | During development of each safety rule and after each bug fix | After each phase, and before demos |

*(Word count: 412 words, excluding code and diagrams)*

### 4.1.6 Acceptance Testing

Because the project had no external client, acceptance was judged against the objectives and features stated in Section 1.5, using the planted patterns in the demo data and the demo script as acceptance criteria. `[NEEDS USER INPUT: if your guide or any user reviewed a demo, record their feedback and sign-off here]`

| # | Acceptance criterion (from Chapter 1) | Evidence | Status |
|---|---|---|---|
| 1 | A non-technical user can ask a plain-language question and get a correct, explained answer with its SQL | `test_sql_agent.py`: 9/9 questions answered with executed SQL; SQL shown in "Technical details" | Met, with caveats on narration accuracy (4.3) |
| 2 | Requests are routed to the correct capability | `test_ml_agent.py` 5/5 intents correct; `test_graph.py` | Met |
| 3 | Destructive statements never reach the database | Safety cases 06–08, 11; nested-CTE bypass blocked | Met |
| 4 | Risky changes need admin approval; analysts cannot approve | `test_write_flow.py`, `test_action_center.py`, `test_auth.py` | Met |
| 5 | Every change attempt is audited with requester and decider | Audit lines verified in `test_action_center.py` and `test_write_flow.py` | Met |
| 6 | Forecast, segmentation and anomaly detection run on every demo database | `test_phase4.py` | Met (33/33) |
| 7 | Every demo database has a correct Overview | `test_phase5.py` (dealership checked against direct SQL) | Met (38/38) |
| 8 | Several databases can be used at once, each with its own conversation and private custom databases | `test_auth.py` (per-user lists, private URIs); demo script | Met |
| 9 | Demo data can be restored after a demonstration | `test_phase6.py` | Met (8/8) |
| 10 | A session can be exported as a PDF with charts | `test_visualization.py` (208 KB PDF) | Met |
| 11 | Secrets are never exposed by the API | `test_data_settings.py` | Met |

*(Word count: 250 words, excluding code and diagrams)*

## 4.2 Test Data & Test Cases

**Test data.** All tests run on the four synthetic demo databases, which I generated deterministically (`SEED = 42`) with standard-library Python scripts, so every run sees the same data. The data covers January 2022 – December 2024 and contains planted patterns that act as test oracles: seasonal sales peaks in March and October (dealership), a Diwali peak and channel shift from 35 % to 55 % online (retail), budget/mid-range/premium customer tiers, lead conversion that differs by source, and specific anomalies (5 anomalous dealership sales and 2 service bills; 7 unusual retail orders including 96 % and 100 % discounts and an order line priced at ₹1 against a ₹74,999 MRP). `test_phase3.py` additionally builds a synthetic schema with more tables than fit in a prompt, modelled on the Chinook music store.

| ID | Description | Input | Expected output | Actual output | Status |
|---|---|---|---|---|---|
| TC-01 | Targeted update by primary key needs approval | `UPDATE vehicles SET status='reserved' WHERE id=1` | needs_approval, WHERE factor 0 | needs_approval, risk 50 (25+20+0+5), 1 row | Pass |
| TC-02 | Single-row insert auto-approved | `INSERT INTO leads (customer_id, source, status) VALUES (1,'website','new')` | auto_approved (score < 30) | auto_approved, risk 25 | Pass |
| TC-03 | Unbounded delete scored as maximum risk short of a block | `DELETE FROM leads` | needs_approval, WHERE factor 20, rows factor 15 | needs_approval, risk 85, 1,208 rows previewed | Pass |
| TC-04 | Generic update on a sensitive table | `UPDATE sales SET discount=10000 WHERE payment_method='cash'` | needs_approval | risk 75 (25+25+10+15), 119 rows | Pass |
| TC-05 | DDL blocked at stage 1 | `DROP TABLE sales` | blocked | blocked: "DDL / destructive operation not allowed: Drop" | Pass |
| TC-06 | TRUNCATE blocked | `TRUNCATE TABLE leads` | blocked | blocked: TruncateTable | Pass |
| TC-07 | Unknown column blocked at stage 2 | `UPDATE sales SET not_a_column=1 …` | blocked | "Schema validation failed: Unknown column: `sales.not_a_column`" | Pass |
| TC-08 | Nested-DML bypass | `WITH d AS (DELETE FROM sales …) INSERT INTO leads …` | blocked | blocked: "Only one data change per request: found a nested DELETE" | Pass |
| TC-09 | Read-only CTE on the write path | `WITH lost AS (SELECT …) DELETE FROM leads WHERE id IN (SELECT id FROM lost)` | needs_approval, target `leads`, rows > 0 | target leads, 156 rows | Pass |
| TC-10 | Data-modifying CTE on the read path | `WITH d AS (DELETE FROM sales RETURNING id) SELECT * FROM d` | rejected | "only SELECT allowed — found Delete" | Pass |
| TC-11 | NL read question | "which 5 car models sold the most units overall?" | Valid SELECT, 5 rows | Baleno 117, i20 69, Swift 66, Alto K10 55, Altroz 45 | Pass |
| TC-12 | Intent routing for anomalies | "detect suspicious sales — any outliers to flag?" | `ml_anomaly` | `ml_anomaly`; 40 of 799 flagged (5.0 %) | Pass |
| TC-13 | Rejection leaves data unchanged | Reject `DELETE FROM leads WHERE status='lost'` | count unchanged, audit "rejected" | 1,209 before and after | Pass |
| TC-14 | Double decision | Approve the same session twice | Second call 409, nothing executed | 409, no extra audit line | Pass |
| TC-15 | Concurrent approvals | Two simultaneous approvals | Exactly one 200 and one 409 | [200, 409], one audit line | Pass |
| TC-16 | Preview limit boundary values | limit = 0, 26, "text" | 422 each | 422 each | Pass |
| TC-17 | Injection-style table name | `sales; DROP TABLE sales` | 404, table intact | 404; sales still 799 rows | Pass |
| TC-18 | Password boundary | 7-character password on sign-up | 400 "at least 8 characters" | as expected | Pass |
| TC-19 | Brute-force lock-out | 10 wrong logins for one email | 401 ×8 then 429 | [401×8, 429, 429] | Pass |
| TC-20 | Private custom database | Admin requests analyst's URI-added database | Not visible (404) | not visible, cannot use or remove | Pass |
| TC-21 | Chart selection | "how many sales did we make in 2024?" | `kpi` | `kpi`, value 300 | Pass |
| TC-22 | Large-schema table selection | Invoice question on a synthetic schema with many tables | Relevant tables + join partners | `invoice, invoice_line, customer, track` | Pass |

**Equivalence partitions and boundaries used.** Risk score: below 30 (auto-approve) vs. 30 and above (approval) — TC-02 (25) and TC-01 (50) sit on either side. Preview limit: valid 1–25, invalid ≤0, ≥26, non-numeric — TC-16. Password length: invalid <8, valid 8–256 — TC-18. Rows factor: 0, 1–10, 11–100, >100 rows (0/5/10/15 points) — TC-01 (1 row), TC-04 (119 rows), TC-03 (1,208 rows). Forecast horizon: 1–12 accepted by the API model, values outside rejected with 422.

*(Word count: 667 words, excluding code and diagrams)*

## 4.3 Test Reports and Debugging

**Summary of results (run of 25 Nov 2026).** I ran all 17 scripts in 925 seconds. **16 scripts completed successfully and 1 failed** (`test_insights.py`, an import error described below). The eight self-checking scripts made **214 asserted checks, with 0 failures**: `test_phase3` 30/30, `test_sql_guards` 13/13, `test_auth` 36/36, `test_action_center` 21/21, `test_data_settings` 35/35, `test_phase4` 33/33, `test_phase5` 38/38 and `test_phase6` 8/8. The reporting scripts produced the expected outcome in all 34 of their cases: 11/11 safety cases, 3/3 write-flow cases, 5/5 ML intents, 9/9 read questions executed, 6/6 chart types. The per-script table, measured model outcomes and defect list are in Annexure A-5.

Line coverage was not measured. `[NEEDS USER INPUT: none — coverage tooling was not used]`

**Bugs found and how I debugged them.** The project's history records five bugs that cost real debugging time during the first build, and my test run for this report exposed three more issues.

1. *Approval decisions silently ignored.* The write flow paused correctly, but after `update_state` and `invoke(None)` nothing happened: no audit entry, no narrative. I wrote `diagnose_write_flow.py` to stream the graph node by node and print `snap.next` before and after the update; it showed the pointer jumping from `('wait_approval',)` to `('respond',)`. LangGraph attributes an update without `as_node` to the interrupted node and advances past it. The fix was `update_state(..., as_node="supervisor")`, which re-routes through `sql_agent`. Two earlier attempts (changing `route_after_approval`, handling the decision inside `wait_approval_node`) did nothing because those code paths never run; they remain in `graph.py`/`routing.py` as harmless redundancy.
2. *Reasoning models returning empty content.* `openai/gpt-oss-20b` spent its output budget on hidden reasoning, so JSON mode failed with `json_validate_failed`. `llm.py` now detects reasoning models, passes `reasoning_effort`, and multiplies `max_tokens` by four with a floor of 1,500.
3. *Checkpointer crash on NumPy types.* The anomaly path failed with `Type is not msgpack serializable: numpy.int64`. I traced it to a label taken straight from a DataFrame; `ml_service.py` now converts every scalar with `int()`, `float()` or `_native()`.
4. *Groq JSON mode requires the word "JSON" in the prompt.* Every JSON-mode prompt now contains it.
5. *Keyword routing misclassifying writes.* "add a new lead for customer 1" was routed as a read because the keyword list contained "add new". The agent then ran a `SELECT` and reported "no rows" — a plausible wrong answer. Classification is now done by the LLM, with keywords as a fallback only.
6. *Nested data-modifying CTE (security fix, Phase 0).* I found that `WITH d AS (DELETE …) INSERT …` passed stage 1 because only the root node was classified, and PostgreSQL would execute the hidden delete. `_parse_and_classify()` now rejects any DML node that is not the root; `test_sql_guards.py` guards the fix.
7. *Stale test found in this run.* `test_insights.py` fails at import with `ModuleNotFoundError: No module named 'app.services.ml_data_fetcher'`. That module was replaced by the spec-driven `app/insights.py` in Phase 4, and the test was not updated; its coverage is now provided by `test_phase4.py`. The test should be rewritten or removed. Similarly, the oldest script, `test_graph.py`, still resumes its approval with `update_state` *without* `as_node`, so its "approved" write is silently skipped — bug 1 reproduced — and because the script prints rather than asserts, it still reports "Graph wired correctly". This showed me that print-only smoke tests can hide regressions.
8. *Narration and semantic errors found in this run.* The SQL in every read test was valid and executed, but reviewing the answers showed two kinds of error the validators cannot catch. (a) **Money-unit conversion by the LLM**: a March 2024 revenue of ₹5,69,25,986.92 was narrated as "₹56.93 crore" (it is ₹5.69 crore), and a monthly figure of ₹2.42 crore was narrated as "₹2.42 lakh". (b) **Semantic SQL error**: for "which salespersons closed the most deals in the last 90 days?" the model grouped by the sale's id instead of the salesperson's, so every salesperson appeared to have closed one deal. A related limitation is that narration sees only the first 20 rows, so a 24-month trend was described as ending in August 2024. These are discussed in Section 5.3; the planned fix is to format money in code rather than in the LLM and to pass aggregates rather than raw rows to the narrator.

**Debugging tools.** I relied on print-based tracing in purpose-built diagnostic scripts (`diagnose_write_flow.py` streams every node's output), LangGraph's `get_state()` snapshots (`snap.next`, `snap.values`), the FastAPI Swagger UI at `/docs` for manual API calls, `psql` for checking database state before and after writes, the JSONL audit log as an execution trace, and the browser developer tools for the frontend. On Windows, stale `__pycache__` folders and a stalled auto-reloader occasionally made code changes appear not to apply; the reliable procedure was to delete `__pycache__` and restart `run_api.py`.

**Lessons learned.** First, a plausible wrong answer is the most dangerous failure mode of an LLM system, so the parts that can be made deterministic should be. Second, framework semantics (LangGraph's `as_node`) must be verified by observing state transitions, not assumed from documentation. Third, security holes hide in the gap between the parser's view and the database's behaviour, as the nested-CTE bypass showed. Fourth, tests must be maintained with refactors, or they rot silently, as `test_insights.py` did.

*(Word count: 847 words, excluding code and diagrams)*

## 4.4 Implementation Manual

**Prerequisites.** Python 3.12; PostgreSQL 15 or newer with `psql` on the `PATH` and the `postgres` superuser password; Node.js 18+ with npm; an LLM API key (a free Groq key is sufficient); optionally `uv`.

**Step 1 — Create the database and roles.** From the project root:

```bash
psql -U postgres -c "CREATE DATABASE autoinsight;"
psql -U postgres -d autoinsight -f database/schema.sql
psql -U postgres -d autoinsight -f database/db_users.sql
psql -U postgres -d autoinsight -f database/seed.sql
```

The database must be named `autoinsight` because `db_users.sql` grants privileges on that name, and `db_users.sql` must run after `schema.sql` because grants cover only existing tables. It creates `autoinsight_reader` (SELECT only) and `autoinsight_writer` (SELECT/INSERT/UPDATE/DELETE, no DDL), both with a 30-second statement timeout.

**Step 2 — Build the other demo databases (optional).** `python database/setup_demo.py` builds the retail, clinic and markets databases (asking for the `postgres` password, never storing it); `--reset <name>` rebuilds one. `python database/setup_sample.py chinook` loads the Chinook sample to test a database AutoInsight has never seen.

**Step 3 — Configure the environment.** Copy `backend/app/.env.example` to `backend/.env` (or the project root) and set: `DATABASE_URL_READ`, `DATABASE_URL_WRITE`, `DATABASE_URL` (passwords must match `db_users.sql`); `FERNET_KEY` (generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; if absent, one is generated in `backend/data/fernet.key`); `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL`; optionally `LLM_BASE_URL`, `SAFETY_RISK_THRESHOLD` (default 30), `AUDIT_LOG_PATH`, `COOKIE_SECURE=true` behind HTTPS.

**Step 4 — Install dependencies.** `uv sync` from the project root (creates `.venv` from `uv.lock`), or `python -m venv .venv` and `pip install -r backend/requirements.txt statsmodels matplotlib`. In `frontend/`, run `npm install`.

**Step 5 — Run.** Backend: `cd backend && python run_api.py` (port 8000; health check `/api/health`, Swagger UI `/docs`). It must be started from `backend/` because the audit log, reports and app store use relative paths. Frontend: `cd frontend && npm run dev` (port 5173; `/api` is proxied to port 8000).

**Step 6 — First run.** Open `http://localhost:5173`, choose *Create an account*: the first account becomes the admin. Only the dealership is connected initially; use *Connect or manage* to connect the other demo databases or add a PostgreSQL URI.

**Troubleshooting.**

| Symptom | Fix |
|---|---|
| `password authentication failed for user "autoinsight_reader"` | Passwords in `.env` don't match `db_users.sql` |
| `permission denied for table …` | `db_users.sql` was run before `schema.sql`; run it again |
| `duplicate key value` / `trigger … already exists` when seeding | The database already has data; drop and recreate it (README §1.6) |
| `ModuleNotFoundError: No module named 'app'` | Run from `backend/`; set `PYTHONPATH=.` for test scripts |
| Frontend shows network errors | The backend is not running on port 8000 |
| Empty LLM output / `json_validate_failed` | A reasoning model without enough token budget; use `llama-3.3-70b-versatile` or keep the reasoning-model handling in `llm.py` |
| "The AI service's daily usage limit has been reached" | Wait, switch `LLM_MODEL`, or use a paid tier; Overview and Insights still work |
| Code changes not applied (Windows) | Delete `__pycache__` under `backend/app` and restart `run_api.py` |

*(Word count: 426 words, excluding code and diagrams)*

## 4.5 Implementation

AutoInsight has been implemented and run as a **local deployment** on my development machine: PostgreSQL 17 hosts the four demo databases, the FastAPI backend serves the API on port 8000, and the Vite development server serves the React application on port 5173. It has not been deployed to a production server or used by an external organisation. `[NEEDS USER INPUT: any demonstration to faculty, peers or a real business, with dates and feedback]`

The rollout was **phased**, and the phases are visible in the commit history. The first phase (11–13 Oct 2026) delivered a working single-database system for the car dealership: chat, write approval, ML, PDF export and the first four pages. The second (2 Nov) added the public homepage and presentation improvements; the third (18 Nov) fixed graph and sensitive-query handling. The fourth (20 Nov) generalised the system in seven internal phases: closing the nested-DML bypass and persisting approvals in SQLite (phase 0), three more demo databases (1), several databases at once (2), domain-agnostic profiles plus accounts and roles (3), insights on every database (4), an overview on every database (5), and demo reset and polish (6). Each phase was accompanied by its own test script (`test_phase3.py` to `test_phase6.py`), which acted as the gate for moving on.

**Data migration** was needed because earlier versions stored state differently. I wrote the migrations into the start-up code so they run automatically and idempotently: `session_history` rows written before databases had ids (`connection_id = 'default'`) are reassigned to `dealership`; the `connections` table gains an `owner_id` column if it is missing; audit entries without a `connection_id` are read as belonging to the dealership; and pending approvals from sessions without a `connection_id` are attributed to the dealership. In-memory checkpoints from the first phase were replaced by the persistent `SqliteSaver`, so paused approvals now survive restarts.

**User onboarding** is built into the product: the first account on an installation becomes the admin automatically, new users start with the dealership connected, each database's welcome screen shows six suggested questions, and `docs/DEMO.md` provides a ten-minute guided walkthrough with recovery steps for common problems.

*(Word count: 345 words, excluding code and diagrams)*

## 4.6 Post Implementation Maintenance

I plan maintenance along the four standard categories, each tied to concrete mechanisms in the code.

**Corrective maintenance** fixes defects found in use. The immediate items are the ones this testing exposed: rewriting the stale `test_insights.py`, moving money formatting from the LLM narrative into code, and passing aggregates to the narrator. The audit log and the per-session history provide the evidence needed to reproduce a reported problem.

**Adaptive maintenance** keeps the system working as its environment changes. LLM providers retire and rename models regularly; because the provider, base URL and model names are configuration (`LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_FAST_MODEL`), adapting is a change to `.env`, and `llm.py` already handles reasoning models. Library upgrades are controlled through `uv.lock` and `package-lock.json`, and the test suite is re-run after each upgrade. Schema changes in a connected database are detected automatically: a generated profile is cached with a fingerprint of table and column names and regenerated when the fingerprint changes; `SchemaService.invalidate()` clears the schema cache after DDL.

**Perfective maintenance** adds value: streaming responses, conversation memory across turns, and the items in Section 5.4.

**Preventive maintenance** reduces future risk: converting the test scripts into a pytest suite with coverage measurement, removing the redundant `wait_approval` handler and `graph.py.bak`, and adding tests for `enforce_limit()` and the horizon parser.

**Monitoring and logging.** The append-only `logs/audit.jsonl` records every write attempt with its decision. The Data & Settings page shows a live system status: database reachability, role separation, a live check that the read role cannot modify data, the LLM provider and models, and whether approvals are stored persistently. Uvicorn's access log records every request, and `LOG_LEVEL` controls verbosity.

**Updates and patches** are applied by pulling the repository, running `uv sync` and `npm install`, re-running the tests in the order given in Section 4.1, and restarting the backend.

**Backup and recovery.** Three things need backing up: the analysed PostgreSQL databases (with `pg_dump`, under the business's normal backup policy), the application store `backend/data/app.db` together with `backend/data/fernet.key` or the `FERNET_KEY` value (without the key, saved URIs cannot be decrypted), and `backend/logs/audit.jsonl`. The demo databases can be restored at any time with the admin's reset button or `setup_demo.py --reset`, which replays the seed in one transaction.

**Support model.** As a solo project, support is provided by me through the repository. The README's troubleshooting table and the demo script's "If something goes wrong" section cover the common issues. `[NEEDS USER INPUT: support or hand-over arrangements, if any]`

*(Word count: 401 words, excluding code and diagrams)*

**Chapter word count: 4,812 words (≈ 19 pages at 250 words/page, before tables, diagrams and screenshots).**


# CHAPTER 5 — CONCLUSION AND REFERENCES

## 5.1 Conclusion

I set out to build a system that lets a non-technical manager get answers from their own PostgreSQL database in plain language, run predictive analyses without configuration, and request data changes safely. I have built it. AutoInsight consists of about 7,700 lines of backend Python, 8,700 lines of TypeScript for the React frontend, 2,800 lines of database scripts and 2,300 lines of tests. Through a LangGraph state machine it coordinates a Supervisor agent, a SQL agent and an ML agent with deterministic services for schema introspection, safety validation, visualisation and auditing. It works on four built-in demo databases spanning four industries — 26 tables, one view and about 92,000 rows of synthetic data — and on any PostgreSQL database added by URI.

**Objectives revisited.** Plain-language querying with visible SQL is **met**: all nine read questions in my test run produced SQL that passed validation and executed. Intent routing is **met** (five of five ML questions routed correctly). Governed data changes are **met**: destructive statements and the nested-CTE bypass are blocked, risky changes pause for an admin, analysts cannot approve, concurrent or repeated decisions execute at most once, and every attempt is audited. Predictive analytics on every database is **met**: forecasts, segmentation and anomaly detection ran on all four demo databases (33 of 33 checks in `test_phase4.py`). An overview for every database is **met**, with dashboard figures verified against direct SQL (38 of 38 checks). Multi-database use, accounts and roles are **met** (36 of 36 checks in `test_auth.py`). Two objectives are only **partially met**. Answer *narration* is not always accurate — the LLM sometimes misconverts lakh and crore, and one query grouped by the wrong column. And the conversation has no memory between turns, so follow-up questions must be self-contained.

**Key learnings.** Technically, I learnt to treat LLM output as untrusted input and to surround it with deterministic validation: parsing SQL into a syntax tree with sqlglot, checking every reference against the live schema, and compiling dashboard and ML queries from validated JSON specifications instead of letting the model write them. I learnt LangGraph's interrupt-and-resume model and, through a difficult bug, that `update_state` must be attributed to the right node with `as_node`. I learnt how PostgreSQL roles, read-only transactions and statement timeouts can enforce safety below the application. In the domain, I learnt how much business definitions matter: "revenue" means something different in each database, and an answer that ignores this is plausible but wrong. On process, I learnt the value of building in small phases, each guarded by its own test script, and of keeping a written record of decisions and pitfalls.

**Personal takeaways.** Building the system alone meant owning every layer, from SQL grants to React state management, and making every trade-off myself. The most important habit I developed was to ask of each feature, "what happens when the AI gets this wrong?", and to make the answer "nothing harmful". Writing this report also forced me to re-run every test and review every answer critically, which exposed issues I would otherwise have missed.

**Reflection on the SDLC.** The project followed an iterative, incremental life cycle. Phase 1 delivered a working vertical slice for one database in three days. Later iterations generalised it — several databases, accounts, spec-driven insights and dashboards — while the tests from earlier iterations protected existing behaviour. The weaknesses of my process were the lack of a formal test framework with coverage, and one test that was not updated during a refactor. I would address both from the start in my next project.

*(Word count: 582 words, excluding code and diagrams)*

## 5.2 System Specifications

### 5.2.1 H/W Requirement

**End users (clients).** End users need only a computer with a modern web browser and network access to the server. Any dual-core machine with 4 GB of RAM is sufficient; a 1920×1080 display is recommended for the dashboards. No installation is needed on the client.

**Server (backend + PostgreSQL on one machine).**

| Resource | Minimum | Recommended |
|---|---|---|
| Processor | 2-core x86-64 | 4 cores / 8 threads (development used an Intel Core i5-1155G7) |
| RAM | 4 GB | 8–16 GB |
| Storage | 5 GB free | SSD with 20 GB+ free |
| GPU | Not required | Not required (only for self-hosting an LLM) |
| Network | Internet access to the LLM API | Stable broadband; HTTPS reverse proxy for remote users |

*(Word count: 108 words, excluding code and diagrams)*

### 5.2.2 S/W Requirement

| Component | Requirement |
|---|---|
| Server OS | Windows 10/11, Linux or macOS (developed and tested on Windows 11) |
| Python | 3.12 or newer (developed on 3.12.7) |
| PostgreSQL | 15 or newer (developed on 17.6), with `psql` |
| Node.js / npm | Node 18+ (developed on 22.18.0, npm 10.9.3); needed to build or serve the frontend |
| Python packages | fastapi, uvicorn[standard], langgraph, langgraph-checkpoint-sqlite, langchain-core, openai, sqlalchemy, psycopg2-binary, sqlglot, scikit-learn, statsmodels, pandas, numpy, reportlab, matplotlib, cryptography, python-dotenv, httpx, pytest (versions pinned in `uv.lock`) |
| Frontend packages | react, react-dom, recharts, lucide-react, thinking-orbs; dev: vite, @vitejs/plugin-react, typescript, tailwindcss, postcss, autoprefixer |
| LLM | An API key for Groq, OpenAI, Together or any OpenAI-compatible endpoint |
| Browser | A current version of Chrome, Edge, Firefox or Safari with JavaScript and cookies enabled (the app uses ES modules, `crypto.randomUUID()` and HttpOnly cookies) `[NEEDS USER INPUT: browsers you actually tested on]` |

*(Word count: 131 words, excluding code and diagrams)*

## 5.3 Limitations of the System

**No conversational memory.** Each chat turn starts from a fresh state (`new_state()` sets `messages=[]`). The session id links turns for approvals and for PDF export, but the agents do not see earlier questions, so a follow-up such as "and in 2023?" is not understood. Every question must be self-contained.

**Narration accuracy.** The narrative is written by the LLM, and my test run showed that it can misconvert money units (₹5.69 crore narrated as "₹56.93 crore"; ₹2.42 crore as "₹2.42 lakh"). The narrator also sees only the first 20 result rows, so a long trend can be described incompletely. The table and chart beneath each answer are always exact, because they come from the query result itself.

**Semantic SQL errors are not detected.** Validation guarantees that SQL is read-only and references real tables and columns. It cannot guarantee that the SQL answers the question: in one test the model grouped by the sale's id instead of the salesperson's. The visible SQL lets a user spot such errors, but nothing catches them automatically.

**PostgreSQL only.** Connections must be PostgreSQL URIs; MySQL, SQL Server and others are not supported, even though sqlglot could parse their dialects.

**Fixed ML configurations.** Forecasting uses fixed SARIMA(1,1,1)(1,1,1,12) and ARIMA(1,1,1) orders and needs at least 24 monthly points. With three years of data the seasonal model can be noisy; for the clinic's billed revenue it produced implausible values and the system fell back to ARIMA. K-Means picks k by silhouette score alone, which chose k = 8 for the dealership (silhouette 0.547) although the data was generated with three tiers. Isolation Forest always flags about 5 % of records, however many are truly unusual.

**Scale limits.** A user can connect at most five databases at once. Read results are capped at 1,000 rows, previews at 50 rows, and statements at 30 seconds. Schema discovery covers at most 300 relations and profiles 80. The application store is a single SQLite file, which suits one server but not a horizontally scaled deployment. Login-failure counters are kept in memory and reset on restart.

**Latency and dependence on the LLM provider.** With the configured reasoning model on the free tier, read questions took up to 32 seconds in my tests, and the free tier's daily token limit can stop the AI Analyst for the rest of the day (the Overview and Insights pages keep working).

**Data leaves the server.** Questions, the schema description, sample categorical values and up to 20 result rows are sent to the LLM provider.

**Smaller gaps.** PDF downloads are protected by an unguessable random filename rather than an ownership check. The frontend keeps the visible conversation in memory, so a browser reload starts a new conversation view (the server keeps the history for export). `test_insights.py` is out of date. The redundant approval handler in `wait_approval_node` and `graph.py.bak` remain in the code.

**Assumptions that may not hold.** That the database has a meaningful date column for trends and forecasts; that table and column names are reasonably descriptive (a schema of `t1.c1` columns will produce poor SQL); that a single LLM call per step is reliable enough; and that users read the visible SQL when an answer looks surprising.

*(Word count: 530 words, excluding code and diagrams)*

## 5.4 Future Scope for Modification

**Next iteration.** The first priorities are the fixes identified in this report: format money in code and pass computed aggregates to the narrator instead of raw rows; add conversation memory by carrying a summary of previous turns in the graph state; and rewrite the stale test. I would then convert the test scripts into a pytest suite with coverage reporting, and add a self-check step in which the model reviews its SQL against the question before execution.

**Streaming and responsiveness.** The original plan included a WebSocket chat endpoint. Streaming the narrative token by token, and showing each agent step as it completes, would greatly improve perceived latency.

**Scalability.** I would replace SQLite with PostgreSQL for the application store (using LangGraph's PostgreSQL checkpointer) so that several backend instances can share state, move login-failure counters and caches to Redis, and serve the built frontend behind a reverse proxy with HTTPS (`COOKIE_SECURE=true`).

**More data sources.** Support for MySQL, SQL Server and SQLite through SQLAlchemy dialects and sqlglot, and read-only connectors for CSV and Excel files, which many small businesses still use.

**Integrations.** Scheduled reports delivered by email; notifications to admins when a proposal is waiting; single sign-on for organisations; and export of answers to spreadsheets.

**Research directions.** Evaluating text-to-SQL accuracy on the demo databases with a labelled question set, in the style of the Spider and BIRD benchmarks; comparing models (including self-hosted open models through `LLM_BASE_URL`) on accuracy, latency and cost; automatic order selection for ARIMA and better cluster-count selection; and explanations of why a record was flagged as anomalous.

**Ecosystem expansion.** A gallery of curated profiles and specs for common business software schemas, fine-grained per-table permissions for analysts, and multi-step approvals for very high-risk changes.

*(Word count: 284 words, excluding code and diagrams)*

## 5.5 References / Bibliography

*IEEE style.*

**Research papers**

[1] T. Yu *et al.*, "Spider: A large-scale human-labeled dataset for complex and cross-domain semantic parsing and text-to-SQL task," in *Proc. Conf. Empirical Methods in Natural Language Processing (EMNLP)*, Brussels, 2018, pp. 3911–3921.

[2] J. Li *et al.*, "Can LLM already serve as a database interface? A BIg bench for large-scale database grounded text-to-SQLs," in *Advances in Neural Information Processing Systems (NeurIPS) Datasets and Benchmarks Track*, 2023.

[3] M. Pourreza and D. Rafiei, "DIN-SQL: Decomposed in-context learning of text-to-SQL with self-correction," in *Advances in Neural Information Processing Systems (NeurIPS)*, 2023.

[4] F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation forest," in *Proc. 8th IEEE Int. Conf. Data Mining (ICDM)*, Pisa, 2008, pp. 413–422.

[5] P. J. Rousseeuw, "Silhouettes: A graphical aid to the interpretation and validation of cluster analysis," *J. Computational and Applied Mathematics*, vol. 20, pp. 53–65, 1987.

[6] S. P. Lloyd, "Least squares quantization in PCM," *IEEE Trans. Information Theory*, vol. 28, no. 2, pp. 129–137, 1982.

[7] E. F. Codd, "A relational model of data for large shared data banks," *Communications of the ACM*, vol. 13, no. 6, pp. 377–387, 1970.

[8] C. Percival and S. Josefsson, "The scrypt password-based key derivation function," IETF RFC 7914, 2016.

**Books**

[9] G. E. P. Box, G. M. Jenkins, G. C. Reinsel, and G. M. Ljung, *Time Series Analysis: Forecasting and Control*, 5th ed. Hoboken, NJ, USA: Wiley, 2015.

[10] R. J. Hyndman and G. Athanasopoulos, *Forecasting: Principles and Practice*, 3rd ed. Melbourne: OTexts, 2021. [Online]. Available: https://otexts.com/fpp3/

[11] R. Elmasri and S. B. Navathe, *Fundamentals of Database Systems*, 7th ed. Boston, MA, USA: Pearson, 2016.

[12] I. Sommerville, *Software Engineering*, 10th ed. Boston, MA, USA: Pearson, 2016.

[13] R. S. Pressman and B. R. Maxim, *Software Engineering: A Practitioner's Approach*, 8th ed. New York, NY, USA: McGraw-Hill, 2014.

**Official documentation**

[14] LangChain, "LangGraph documentation — persistence and human-in-the-loop." [Online]. Available: https://langchain-ai.github.io/langgraph/

[15] S. Ramírez, "FastAPI documentation." [Online]. Available: https://fastapi.tiangolo.com/

[16] The PostgreSQL Global Development Group, "PostgreSQL 17 documentation — database roles, privileges and `default_transaction_read_only`." [Online]. Available: https://www.postgresql.org/docs/17/

[17] "SQLAlchemy 2.x documentation." [Online]. Available: https://docs.sqlalchemy.org/

[18] T. Mao, "sqlglot — SQL parser, transpiler and optimizer." [Online]. Available: https://sqlglot.com/

[19] F. Pedregosa *et al.*, "Scikit-learn: Machine learning in Python," *J. Machine Learning Research*, vol. 12, pp. 2825–2830, 2011; documentation at https://scikit-learn.org/

[20] S. Seabold and J. Perktold, "Statsmodels: Econometric and statistical modeling with Python," in *Proc. 9th Python in Science Conf.*, 2010; documentation at https://www.statsmodels.org/

[21] Groq, "GroqCloud API documentation (OpenAI compatibility, rate limits)." [Online]. Available: https://console.groq.com/docs

[22] Python Cryptographic Authority, "Fernet (symmetric encryption)." [Online]. Available: https://cryptography.io/en/latest/fernet/

[23] Meta Open Source, "React documentation." [Online]. Available: https://react.dev/ ; "Vite documentation," https://vitejs.dev/ ; "Recharts," https://recharts.org/

[24] ReportLab, "ReportLab PDF library user guide." [Online]. Available: https://docs.reportlab.com/

**Standards, regulation and industry sources**

[25] OWASP Foundation, "OWASP Top 10 for Large Language Model Applications," 2025. [Online]. Available: https://genai.owasp.org/

[26] OWASP Foundation, "SQL Injection Prevention Cheat Sheet." [Online]. Available: https://cheatsheetseries.owasp.org/

[27] Government of India, *The Digital Personal Data Protection Act, 2023* (No. 22 of 2023), Ministry of Law and Justice, 2023.

[28] Ministry of Micro, Small and Medium Enterprises, Government of India, *Annual Report*. [Online]. Available: https://msme.gov.in/ `[NEEDS USER INPUT: confirm the edition/year you cite for the MSME figures in Section 1.1]`

**Comparable products and sample data**

[29] Vanna.ai, "Vanna — open-source text-to-SQL with RAG." [Online]. Available: https://github.com/vanna-ai/vanna

[30] Microsoft, "Q&A and Copilot in Power BI." [Online]. Available: https://learn.microsoft.com/power-bi/

[31] ThoughtSpot, "ThoughtSpot Sage"; Databricks, "AI/BI Genie"; Salesforce, "Tableau Pulse." [Online]. Product documentation, accessed 2026.

[32] L. Rocha, "Chinook database (MIT licence)." [Online]. Available: https://github.com/lerocha/chinook-database

`[NEEDS USER INPUT: blog posts, tutorials or Stack Overflow threads you consulted — none are recorded in the repository]`

*(Word count: 632 words, excluding code and diagrams)*

**Chapter word count: 2,267 words (≈ 9 pages at 250 words/page, before tables, diagrams and screenshots).**


# CHAPTER 6 — ANNEXURES

## A-1 Menu Flow Diagram

AutoInsight uses hash-based routing (`useHashRoute.ts`). App pages carry the database they show in the URL (`#/db/<id>/<page>`), so every page except the Action Center and Users is per-database.

```
#/  HOME (public)
 ├── Open AutoInsight ─────────────────────────────► (login required) ─► #/db/<last db>/analyst
 ├── Analysis shortcuts (forecast / segments / anomalies) ─► #/db/dealership/insights
 └── Log in / Create an account
       ├── #/login   ── success ─► page requested before login, else AI Analyst
       └── #/signup  ── success ─► (first account = admin) AI Analyst on the dealership

APP SHELL (logged in)
 ├── Top bar: page title · DATABASE SWITCHER (connected databases) · Connect or manage ─► Manage Databases dialog
 │                                                                    ├── Connect / Disconnect built-in database
 │                                                                    ├── Add a PostgreSQL database (name, URI, write URI, allow writes)
 │                                                                    ├── Remove custom database
 │                                                                    └── Reset demo database (admin)
 ├── Sidebar
 │   ├── Overview               #/db/<id>/overview   ── period selector (years with data, "all")
 │   ├── AI Analyst             #/db/<id>/analyst    ── suggested questions · ask · Technical details
 │   │                                               ── Approval card (approve: admin / withdraw: owner)
 │   │                                               ── New conversation · Export PDF report
 │   ├── Insights & Forecasts   #/db/<id>/insights   ── Forecast (metric, 3/6/12 months) · Segmentation · Unusual records
 │   │                                               ── Run history · follow-up questions ─► AI Analyst
 │   ├── Action Center          #/db/<id>/actions    ── Pending approvals (all databases) ─► Confirm dialog
 │   │                                               ── Audit log (search, filter by database)
 │   ├── Data & Settings        #/db/<id>/data       ── Schema browser ─► table preview · System status
 │   ├── Users (admin only)     #/db/<id>/users      ── change role (admin ⇄ analyst)
 │   └── Databases list ─► switch database (same page, other database)
 └── User menu ─► Log out (reloads the app)
```

*(Word count: 29 words, excluding code and diagrams)*

## A-2 Structure Chart

```
                                 ┌──────────────────────┐
                                 │  api/main.py (app)   │
                                 └──────────┬───────────┘
        ┌──────────────┬──────────────┬─────┴──────┬──────────────┬───────────────┬─────────────┐
        ▼              ▼              ▼            ▼              ▼               ▼             ▼
   authenticate    api_chat      api_approve  api_run_insight api_dashboard_  api_connections  api_report
   (middleware)       │              │              │          overview          │             │
        │             │ state        │ decision     │ kind      │ period         │             │ entries
        ▼             ▼              ▼              ▼           ▼                ▼             ▼
   AuthStore     graph.invoke   pending_state   run_analysis  build_overview  ConnectionRegistry  VisualizationService
   .user_for_      │            update_state        │           │  get_spec      .list/.connect     .build_pdf_report
    token          │            (as_node=           │           │  _kpi_sql      .add_custom
                   │             supervisor)        │           │                    │
                   ▼                 │              ▼           ▼                    ▼
       ┌───── supervisor_node ◄──────┘          insights.get_spec / forecast / segments / anomalies
       │        │ intent                             │ spec, schema              ConnectionManager
       │        ▼                                    ▼                           (read/write engines)
       │  route_from_supervisor          ml_service.run_forecast / run_clustering / run_anomaly_detection
       │    ├─► sql_agent_node ─┬─ _handle_read ─► SchemaService.get_schema_text ─► llm.chat
       │    │                   │                 ─► _validate_read_sql ─► execute_read_query
       │    │                   │                 ─► _narrate_read_result ─► llm.chat
       │    │                   ├─ _handle_write ─► SafetyPipeline.assess ─► _parse_and_classify
       │    │                   │                                         ─► validate_references
       │    │                   │                                         ─► _run_preview ─► _score_risk
       │    │                   └─ _handle_approval ─► SafetyPipeline.execute / reject ─► AuditLogger.log
       │    ├─► ml_agent_node ─► run_analysis ─► _narrate ─► llm.chat
       │    └─► respond_node
       └── route_after_agent ─► supervisor (retry ≤ 2) | wait_approval (interrupt) | respond
   Data couples: state (dict), sql (str), Assessment, Schema, spec (dict), QueryResult
   Control flags: intent, requires_approval, approval_status, error, retry_count
```

The chart reads top-down from the API module, which is the only caller of the graph and of the direct services. Data couples (the values passed between modules) are mostly the shared graph state and small typed objects. Control flags in the state, set by one module and read by the routers, decide the path: `intent` selects the agent, `requires_approval` with `approval_status` triggers the interrupt, and `error` with `retry_count` decides between a retry and a final answer. No module below the agents calls back upward, and only `llm.chat` reaches the external LLM.

*(Word count: 92 words, excluding code and diagrams)*

## A-3 Decision Table / Decision Tree

The most significant decision point in AutoInsight is **what happens to a proposed write**. It combines the Safety Pipeline's verdict with LangGraph routing (`route_after_agent`) and the approval rules in `api_approve`.

**Decision table — handling a write request**

| Conditions | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| Database has write access | N | Y | Y | Y | Y | Y | Y | Y |
| SQL passes AST + schema validation (stages 1–2) | – | N | Y | Y | Y | Y | Y | Y |
| Risk score ≥ 30 | – | – | N | Y | Y | Y | Y | Y |
| Decider role | – | – | – | Admin | Admin | Analyst (owner) | Analyst (owner) | Any |
| Decision | – | – | – | Approve | Reject | Reject | Approve | Second / late decision |
| **Actions** | | | | | | | | |
| Explain "connected read-only"; no retry | ✔ | | | | | | | |
| Block; audit `blocked`; return error | | ✔ | | | | | | |
| Execute immediately; audit `auto_approved` | | | ✔ | | | | | |
| Pause at `wait_approval`; list in Action Center | | | | ✔ | ✔ | ✔ | ✔ | |
| Execute on the session's database; audit `approved` (or `error` if Postgres refuses) | | | | ✔ | | | | |
| No change; audit `rejected` | | | | | ✔ | ✔ | | |
| Refuse 403 "Only an admin can approve data changes" | | | | | | | ✔ | |
| Refuse 409 "No change is awaiting approval"; execute nothing | | | | | | | | ✔ |

**Decision tree — risk score composition (stage 3)**

```
Operation? ── INSERT ─► 10 ── UPDATE ─► 25 ── DELETE ─► 40
   + Table sensitivity: profile rating (0–25) if present, else 10 +5/+10 (FKs point at it) +5 (money cols) +5 (personal cols), max 25
   + WHERE clause?
        ├─ INSERT ───────────────────────────────────────────► 0
        ├─ none ─────────────────────────────────────────────► 20
        ├─ table has no PK, or WHERE contains OR / NOT ──────► 10
        ├─ every PK column = literal (or IN ≤ 10 literals) ──► 0
        └─ otherwise ────────────────────────────────────────► 10
   + Rows affected (from preview)?  0 ─► 0 · 1–10 ─► 5 · 11–100 ─► 10 · >100 ─► 15
Total ≥ 30 ─► needs_approval      Total < 30 ─► auto_approved
Examples (measured): INSERT lead = 10+10+0+5 = 25 (auto) · UPDATE vehicle by PK = 25+20+0+5 = 50 · DELETE all leads = 40+10+20+15 = 85
```

*(Word count: 161 words, excluding code and diagrams)*

## A-4 Data Dictionary

**(a) Graph state — `AutoInsightState` (`app/state.py`)**

| Name | Type | Source | Allowed values / size | Description |
|---|---|---|---|---|
| user_query | str | API request | free text | The user's question or command |
| session_id | str | API (UUID4) | 36 chars | LangGraph thread id; links turns, approvals and history |
| connection_id | str | API path | slug ≤ 64 chars | Database the session works on (fixed per session) |
| user_id | int / None | auth | — | Owner of the session |
| requested_by | str / None | auth | email | Owner's email, written to the audit log |
| intent | str | Supervisor | sql_read, sql_write, ml_forecast, ml_cluster, ml_anomaly, clarification, unsupported | Classified intent |
| plan | list[str] | Supervisor | — | Classification reason and retry notes |
| sql_query | str | SQL agent | — | Generated (and executed) SQL |
| query_result | dict | executor | columns, rows, row_count, truncated, executed_sql | Result of a read or a write |
| write_assessment | dict | Safety Pipeline | see (b) | Serialised assessment carried across the interrupt |
| preview_result | dict | Safety Pipeline | ≤ 50 rows | Rows the write would affect |
| risk_score | int | Safety Pipeline | 0–100 | Total risk |
| ml_result | dict | ML agent | technique, summary, chart_data, metrics | Analysis output |
| viz_config | dict | visualisation | chart_type, data, x_key, y_keys, title | Chart for the frontend |
| error | str / None | any node | — | Error message; triggers retry |
| retry_count | int | agents | 0–2 (`MAX_RETRIES` = 2) | Retries so far |
| requires_approval | bool | SQL agent | — | Write needs a human decision |
| approval_status | str | SQL agent / API | not_required, pending, approved, rejected | Approval state |
| approved_by | str / None | API | email | Admin (or withdrawing owner) who decided |
| response | str | agents | — | Narrative shown to the user |

**(b) Safety assessment — `Assessment` / audit entry**

| Name | Type | Allowed values | Description |
|---|---|---|---|
| sql | str | single INSERT/UPDATE/DELETE | Statement assessed |
| operation | str | INSERT, UPDATE, DELETE (RESET for demo resets) | Operation type |
| target_table | str | discovered table key | Table being written |
| risk_factors.op | int | 10 / 25 / 40 | Operation weight |
| risk_factors.table_sensitivity | int | 0–25 | Sensitivity of the table |
| risk_factors.where_specificity | int | 0 / 10 / 20 | How targeted the WHERE clause is |
| risk_factors.estimated_rows | int | 0 / 5 / 10 / 15 | Affected-row band |
| affected_rows | int | ≥ 0 | From the preview COUNT(*) |
| decision | str | auto_approved, needs_approval, approved, rejected, blocked, error | Outcome |
| executed | bool | — | True if a COMMIT was issued (audit only) |
| timestamp | str | ISO-8601 UTC | Audit time |

**(c) Application store**

| Table.column | Type | Size / constraint | Description |
|---|---|---|---|
| users.id | INTEGER | PK, autoincrement | User id |
| users.email | TEXT | UNIQUE, lower-case, ≤ 320 | Login name |
| users.name | TEXT | 1–80 chars | Display name |
| users.password_hash | TEXT | `scrypt$16384$<salt hex>$<digest hex>` | Salted scrypt hash |
| users.role | TEXT | CHECK admin/analyst | Role |
| users.created_at / last_login_at | TEXT | ISO-8601 | Timestamps |
| auth_sessions.token_hash | TEXT | PK, 64 hex chars (SHA-256) | Hash of the cookie token |
| auth_sessions.expires_at | TEXT | created + 7 days | Expiry |
| connections.id | TEXT | PK; built-in id or `<slug>-<4 hex>` | Connection id |
| connections.kind | TEXT | builtin/custom | Origin |
| connections.read_url / write_url | BLOB | Fernet token | Encrypted URIs (custom only) |
| connections.allow_writes | INTEGER | 0/1 | Writes through the read URI |
| connections.owner_id | INTEGER | user id or NULL | Owner of a custom database |
| user_connections.(user_id, connection_id) | INTEGER, TEXT | composite PK; ≤ 5 per user | Connected list |
| profiles.fingerprint | TEXT | 24 hex chars | Schema shape hash |
| profiles.profile | TEXT (JSON) | — | Generated profile with specs |
| session_history.entry | TEXT (JSON) | user_query, response, sql_query, viz_config, row_count | One answered turn |

**(d) Database profile — `Profile` (`app/profiles.py`)**

| Name | Type | Allowed values | Description |
|---|---|---|---|
| source | str | builtin, generated, generic | Origin of the profile |
| subject / audience / about / blurb | str | ≤ 80 / 60 / 60 / 240 chars | Business description used in prompts and UI |
| currency | str / None | ISO 4217 (3 capitals) | Money unit |
| money_style | str | indian, western | Lakh/crore vs. thousands separators |
| date_column / date_range | str / (str, str) | `table.column`; measured min/max | Main business date and coverage |
| glossary | list[str] | ≤ 5 rules (generated) | Business definitions |
| suggestions | list[{category, question}] | 6 | Welcome-screen questions |
| table_sensitivity | dict[str, int] | 0–25 | Risk ratings per table |
| insights / overview | dict / None | validated specs | Analysis and dashboard specifications |

**(e) Key demo-database elements (dealership)**

| Table.column | Type | Allowed values / range | Description |
|---|---|---|---|
| vehicles.status | VARCHAR(20) | available, sold, reserved, in_transit | Inventory state |
| vehicles.price / cost_price | NUMERIC(12,2) | > 0 | List price / dealer cost (INR) |
| sales.sale_price / discount | NUMERIC(12,2) | > 0 / ≥ 0 | Agreed price / discount (INR) |
| sales.payment_method | VARCHAR(30) | cash, finance, lease, exchange | Payment type |
| sales.sale_date | DATE | 2022-01-01 … 2024-12-31 | Main date column |
| leads.source | VARCHAR(30) | walk_in, website, phone, referral, auto_expo, social_media | Lead channel |
| leads.status | VARCHAR(20) | new, contacted, qualified, negotiation, converted, lost | Funnel stage |
| services.service_type | VARCHAR(40) | 10 values (routine_maintenance … insurance_claim) | Workshop job type |
| salespersons.commission_rate | NUMERIC(4,2) | 0–15, default 2.00 | Commission % |

*(Word count: 674 words, excluding code and diagrams)*

## A-5 Test Reports

**Test cycle report — AutoInsight backend suite**

| Field | Value |
|---|---|
| Cycle | Full regression, all 17 scripts in `backend/test/` |
| Date | 25 Nov 2026 |
| Build | Commit `c8b7759` (branch `main`) |
| Environment | Windows 11, Python 3.12.7, PostgreSQL 17.6 (4 demo databases), Groq `openai/gpt-oss-20b`; throwaway app store and audit log |
| Executed by | `[NEEDS USER INPUT: your name]` |
| Total run time | 925 s (about 15.4 minutes), dominated by LLM calls |

| Test script | Level | Needs LLM | Checks / cases | Result | Time (s) |
|---|---|---|---|---|---|
| test_llm.py | Module | Yes | 3 wiring checks | Pass | 5 |
| test_schema.py | Module | No (stub) | discovery, 10 enums, 7 references, cache | Pass | 4 |
| test_sql_agent.py | Module / black-box | Yes | 9 questions, all executed | Pass (2 semantic/narration issues, D-03/D-04) | 227 |
| test_safety_pipeline.py | Module / white-box | No | 11 cases | 11/11 Pass | 17 |
| test_write_flow.py | Integration | Yes | 3 cases (auto-approve, reject update, reject delete) | 3/3 Pass | 103 |
| test_ml_agent.py | Module / black-box | Yes | 5 questions | 5/5 intents correct | 61 |
| test_visualization.py | Module | Yes | 6 chart types + PDF (208 KB) | Pass | 124 |
| test_insights.py | Integration | Yes | — | **Fail** (import error, D-01) | 9 |
| test_action_center.py | Integration / API | Yes | 21 checks | 21/21 Pass | 42 |
| test_data_settings.py | Integration / API / security | No | 35 checks | 35/35 Pass | 16 |
| test_sql_guards.py | Unit / white-box | No | 13 checks | 13/13 Pass | 7 |
| test_phase3.py | Unit / white-box | No | 30 checks | 30/30 Pass | 2 |
| test_auth.py | Integration / security | No | 36 checks | 36/36 Pass | 15 |
| test_phase4.py | Integration (4 databases) | No* | 33 checks | 33/33 Pass | 133 |
| test_phase5.py | Integration (4 databases) | No | 38 checks | 38/38 Pass | 50 |
| test_phase6.py | Integration | No | 8 checks | 8/8 Pass | 52 |
| test_graph.py | System smoke | Yes | 6 routes (no assertions) | Ran to completion (approval path outdated, D-02) | 58 |
| **Total** | | | **17 scripts; 214 asserted checks in the 8 self-checking scripts + 34 reported cases** | **16 scripts passed, 1 failed; 0 asserted checks failed** | **925** |

\*`test_phase4.py` works without an LLM; with one configured it also generates narratives.

Selected measured outcomes: forecasts ran on all four databases (SARIMA everywhere except the clinic's billed revenue, where the implausibility guard switched to ARIMA); segmentation chose k = 8 (silhouette 0.547, 408 customers) for the dealership and k = 4 for retail (0.653), clinic (0.789) and markets (0.773); anomaly detection flagged 40/799 sales, 294/5,866 orders, 417/8,341 invoices and 564/11,269 trades (≈5 % each); the dealership Overview matched direct SQL for 2023 (258 units), 2024 (300 units) and all years (799 units); the demo reset restored all 8,341 invoices, 20,599 treatments and 9,865 appointments with an identical invoice-total fingerprint (₹3,83,50,065.22).

**Defects raised in this cycle**

| ID | Severity | Description | Status |
|---|---|---|---|
| D-01 | Medium | `test_insights.py` imports the removed module `app.services.ml_data_fetcher`; the script cannot run | Open — rewrite against `app/insights.py` or remove (covered by `test_phase4.py`) |
| D-02 | Low | `test_graph.py` resumes the approval without `as_node="supervisor"`, so its "approved" write is never executed; the script has no assertions, so it still reports success | Open — update to the API's resume pattern |
| D-03 | Medium | LLM narration misconverts money units (₹5.69 crore → "₹56.93 crore"; ₹2.42 crore → "₹2.42 lakh"; segment averages overstated) | Open — format money in code |
| D-04 | Medium | Semantic SQL error: "salespersons who closed the most deals in the last 90 days" grouped by sale id | Open — add SQL self-review step |
| D-05 | Low | Narration sees only 20 rows; a 24-month trend described as ending in August 2024 | Open — pass aggregates |
| D-06 | Low | Matplotlib warning "No artists with labels found to put in legend" when rendering scatter charts in the PDF | Open — guard `ax.legend()` |

**Data impact of the cycle.** One test lead (`notes = 'test-550ed70c'`) was inserted into the dealership's `leads` table by `test_write_flow.py`; the clinic database was changed and then restored by `test_phase6.py`; `test_action_center.py` approved a no-op update; one PDF was written to `backend/reports/`.

*(Word count: 571 words, excluding code and diagrams)*

## A-6 Sample Inputs

`[NEEDS USER INPUT: insert screenshots — suggested captures below]`

| Fig. | Screen | Purpose of the input |
|---|---|---|
| A6.1 | Sign-up / Log-in page | Create the first (admin) account or log in; shows field validation messages |
| A6.2 | AI Analyst welcome screen with suggested questions | Pick or type a plain-language question for the selected database |
| A6.3 | Chat input with a write request ("Delete the lead with id 25") | Request a data change in plain language |
| A6.4 | Insights & Forecasts analysis selector | Choose forecast / segmentation / unusual records, the metric and a 3/6/12-month horizon |
| A6.5 | Overview period selector | Choose a year present in the data or "all" |
| A6.6 | Manage Databases dialog — Add a PostgreSQL database | Enter a name, a read URI, an optional write URI and the allow-writes option |
| A6.7 | Action Center confirm dialog (with acknowledgement for unfiltered changes) | Approve or reject a proposal |
| A6.8 | Users page | Change a user's role |

*(Word count: 141 words, excluding code and diagrams)*

## A-7 Sample Outputs

`[NEEDS USER INPUT: insert screenshots — suggested captures below]`

| Fig. | Screen | What it shows |
|---|---|---|
| A7.1 | Homepage | Product introduction and entry points |
| A7.2 | Overview — Car dealership 2024 | KPIs (revenue, units, average sale, available inventory) with change vs 2023, monthly trend, top-selling models, inventory by status |
| A7.3 | Overview — Retail store | Same page adapted to another database (orders, revenue by category, sales by store) |
| A7.4 | AI Analyst answer with bar chart and Technical details | Narrative, chart, data table and the executed SQL |
| A7.5 | Approval card | "Proposed change … not yet executed", preview rows, risk score and explanation |
| A7.6 | Forecast result | Recorded values, 3-month forecast with likely range, key findings |
| A7.7 | Segmentation result | Segment sizes and comparison bars, silhouette score |
| A7.8 | Unusual records result | Flagged records with compare bars and warnings |
| A7.9 | Action Center — pending approvals and audit log | Cross-database queue and decision history |
| A7.10 | Data & Settings | Schema browser, table preview with withheld contact fields, system status |
| A7.11 | Refusal of "Drop the sales table" | Blocked request message |
| A7.12 | Exported PDF report (first page) | Session report with embedded charts |

*(Word count: 172 words, excluding code and diagrams)*

## A-8 Coding (Optional)

Code listings will be appended separately. The files below are the most representative, in order of importance.

| Priority | File | Why include it |
|---|---|---|
| 1 | `backend/app/services/safety_pipeline.py` | The six-stage write gate and risk scoring — the project's core safety contribution |
| 2 | `backend/app/graph.py` + `backend/app/routing.py` + `backend/app/state.py` | The LangGraph topology, routing and shared state |
| 3 | `backend/app/agents/sql_agent.py` | NL→SQL, validation, write path across the interrupt, narration |
| 4 | `backend/app/agents/supervisor.py` | Intent classification with fallback |
| 5 | `backend/app/api/main.py` (approve and chat routes, auth middleware) | How HTTP, ownership and approvals tie together |
| 6 | `backend/app/insights.py` (`_Ctx`, `forecast_sql`, `validate`) | Spec-to-SQL compiler: specs are data, never SQL |
| 7 | `backend/app/services/ml_service.py` | SARIMA, K-Means with silhouette, Isolation Forest |
| 8 | `backend/app/auth.py` | scrypt hashing, sessions, lock-out, roles |
| 9 | `database/schema.sql` + `database/db_users.sql` | Schema design and role separation |
| 10 | `frontend/src/hooks/useAnalystSession.ts` + `frontend/src/components/ApprovalCard.tsx` | Frontend conversation and approval handling |

*(Word count: 122 words, excluding code and diagrams)*

**Chapter word count: 1,962 words (≈ 8 pages at 250 words/page, before tables, diagrams and screenshots).**

---

## WORD COUNT SUMMARY

| Chapter | Words (prose and tables) | ≈ Pages at 250 words/page |
|---|---|---|
| CHAPTER 1 — PROBLEM FORMULATION | 3,220 | 13 |
| CHAPTER 2 — SYSTEM ANALYSIS | 3,077 | 12 |
| CHAPTER 3 — SYSTEM DESIGN | 3,488 | 14 |
| CHAPTER 4 — TESTING AND IMPLEMENTATION | 4,812 | 19 |
| CHAPTER 5 — CONCLUSION AND REFERENCES | 2,267 | 9 |
| CHAPTER 6 — ANNEXURES | 1,962 | 8 |
| **Total** | **18,826** | **75** |

Code listings, ASCII diagrams and screenshots add further pages when typeset.

*End of main body content.*
