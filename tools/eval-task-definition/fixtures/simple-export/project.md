# Project context: Ledger

Ledger is an internal expense reporting application.

- Backend: Python 3.12, FastAPI, SQLAlchemy, PostgreSQL.
- Frontend: React 18 with TypeScript, Vite.
- Tests: pytest for the backend, Vitest for the frontend.
- Existing modules: `reports` for queries and aggregation, `teams`, `expenses`.
- The report page has a team filter and a month range filter.
- Report totals come from `reports.totals` and render as currency.
- The page loads the report synchronously.
- The largest report the page can display is about 20,000 rows.
- The product targets desktop browsers only.

The imported engineering rules are under `.sek/rules/`.
