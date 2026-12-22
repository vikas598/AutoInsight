# AutoInsight design direction

## Observed system (kept)
Warm off-white canvas, white surfaces, graphite ink, blue #2563eb action, amber for waiting, red for destructive.
Instrument Sans for text, Oxanium for headings, IBM Plex Mono for SQL. Tokens live in src/index.css.

## Problems found in the running app (1211x908)
1. Header, navigation and page title took three rows (~250px) before any content.
2. Action Center: the decision sat below an intro paragraph, a mostly empty summary strip and a repeated header.
3. Pages scrolled twice (window and content pane).
4. Homepage first screen never mentioned approval.

## Direction: the gate
One recurring device: a four-step track (Proposed, Safety checks, Approval, Applied) that shows where a change is
stopped. Anchor type: diagram. Used in chat, Action Center and the homepage demo.
Alternative (not built): a ledger, with every change as a line in a running audit book.

## Not done in this pass
Competitor market profiling, shoot.py / crit_board.py (they render static files, not a signed-in React app).

## Review (2026-12-23)
- Type check passes. slop_lint grade B (4 high: sparkle icon in SchemaBrowser; ChatInput focus outline, not changed here).
- Seen in the browser on the dealership demo: Overview, AI Analyst with a held change, Action Center (1440 and 375), homepage demo (1440 and 375).
- Not exercised: approve/reject, the analyst (non-admin) view, other demo databases, Insights, Data, Users, login.
- contrast.py, assets.md, design-log.json and the studio crit score were not produced.
