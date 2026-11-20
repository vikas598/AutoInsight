# AutoInsight — 10-minute demo script

A walkthrough that shows every main idea: plain-language questions on several databases at once, forecasts and
segments, safe data changes with approval, and accounts. Times are approximate.

## Before the demo (15 minutes earlier)

1. **Start everything.** Postgres running; in one terminal `cd backend && python run_api.py`; in another
   `cd frontend && npm run dev`. Open <http://localhost:5173>.
2. **Accounts.** You need two:
   - **Admin** — the first account on the installation (create it once, ahead of time).
   - **Analyst** — create a second one (e.g. in a private window) to show roles. Keep both logged in, in two
     browser windows.
3. **Databases.** As the admin: **Connect or manage** → connect Retail, Hospital / clinic and Indian markets
   (the dealership is connected already).
4. **Fresh data.** If earlier rehearsals changed data: **Connect or manage** → the reset button next to each demo
   database (admins only; the clinic takes about 20 seconds).
5. **LLM budget.** The free Groq tier allows about 200,000 tokens a day. A rehearsal uses a good part of that, so
   don't rehearse the full script on demo day. If the limit is hit, AutoInsight says so plainly and suggests when to
   try again. The Overview and Insights pages still work: their figures don't need the LLM.

## 1. The idea (1 minute) — homepage

Open <http://localhost:5173/#/>.

> "Every business keeps its records in a database, but getting answers out usually needs someone who writes SQL.
> AutoInsight lets anyone ask in plain language — on any PostgreSQL database — and keeps data changes safe."

Click **Open AutoInsight**.

## 2. A database at a glance (1 minute) — Overview

On **Car dealership → Overview**: revenue, units sold, average sale value with the change against 2023, the monthly
trend, top-selling models and inventory by status.

Switch to **Retail store** in the top bar → the Overview changes to orders, revenue by category, sales by store.

> "Each database gets its own dashboard. For the demo databases it's curated; for a database you add by URI,
> AutoInsight proposes one from its tables — and every figure is computed by code, not by the AI."

## 3. Ask in plain language (2 minutes) — AI Analyst

On **Retail store → AI Analyst**, ask:

- *"What was our total revenue this year?"* — answers for **2024**, the last year in the data, and excludes cancelled
  and returned orders (the database's business rules). Open **Technical details** to show the SQL.
- *"Which product categories brought in the most revenue in 2024?"* — a chart.

Switch to **Hospital / clinic** in the sidebar and ask *"What share of appointments were no-shows each year?"*.

Switch back to **Retail store**: the conversation is still there.

> "Several databases can be open at once; each keeps its own conversation. Open a second tab on another database
> and both work at the same time."

## 4. Forecasts, segments, unusual records (2 minutes) — Insights & Forecasts

On **Hospital / clinic → Insights & Forecasts**:

- **Patient segmentation → Run** — patients grouped by visits and billing; the bar charts compare segments.
- **Forecast → Number of appointments → Run** — the next 3 months with a likely range.

On **Indian markets → Insights & Forecasts → Unusual trades → Run** — trades whose price was far from that day's close.

> "The models are classic, explainable ones — seasonal ARIMA, K-Means, Isolation Forest. What changes per database is
> only which data they read, and that is checked against the schema before anything runs."

## 5. Safe data changes (2 minutes) — the analyst asks, the admin approves

In the **analyst's** window, on **Car dealership → AI Analyst**, ask *"Delete the lead with id 25"*.

- The card shows **Proposed change on Car dealership · not yet executed**, the rows it would affect, and
  **An admin needs to approve this change**. The analyst can only withdraw it.
- Open **Why does this need approval?** — the risk score and why (a delete, on a sensitive table…).

In the **admin's** window, switch to **Retail store** (any other database), then open **Action Center**:

- The request is listed with **Car dealership** and who asked for it. **Approve** → confirm.
- It runs on the dealership database, not the one on screen. The audit log records who asked and who approved.

Show one thing that is never allowed: ask *"Drop the sales table"* → refused before it gets anywhere.

## 6. Any database (1 minute) — optional

If you loaded the Chinook sample (`python database/setup_sample.py chinook`): **Connect or manage → Add a
PostgreSQL database**, paste the URI it printed, then ask *"Which 5 countries have the highest total invoice
amounts?"* — a database AutoInsight has never seen, answered in dollars.

> "The URI is tested, stored encrypted, and never shown again. Without a write URI, the database is read-only."

## 7. Wrap-up (30 seconds)

> "Plain-language answers, several databases at once, forecasts and segments, and data changes that can't happen
> without passing safety checks — and approval when they're risky — with a full audit trail."

## After the demo

As the admin: **Connect or manage** → reset the databases you changed (step 5 deleted a lead on the dealership).

## If something goes wrong

| Problem | What to do |
|---|---|
| "The AI service's daily usage limit has been reached" | Say so; show the Overview and Insights pages, which don't need the LLM. |
| A page says the database is not connected | Press **Connect** on that page. |
| The backend stopped responding after a code change | Stop and restart `python run_api.py`. |
| Data looks different from rehearsal | Reset the database from **Connect or manage**. |
