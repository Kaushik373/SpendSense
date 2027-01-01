# SpendSense

An AI personal finance companion for Indian users (₹, UPI, Indian bank statements).
Chat with your finances, auto-categorise statements, track budgets, goals and commitments, all built on
**agentic AI**: LangGraph agents that reach your data only through a **Model Context Protocol (MCP) server**.

> Status: **M2 · Statement import** complete (CSV / XLSX / XLS / PDF and locked-PDF import with saved column layouts, duplicate-proof re-imports, masking, rule-based categories, import history with undo). M1 · Ledger before it. See [CLAUDE.md](CLAUDE.md) for the full project brief and milestones.

## Repository layout

```
backend/    FastAPI + SQLAlchemy (async) + Alembic; later the MCP server and LangGraph agents (Python)
  app/domain/        entities, errors, repository interfaces (no framework code)
  app/services/      business rules: money, ledger, accounts, categories, auth
  app/repositories/  Postgres implementations of the repository interfaces
  app/api/           thin HTTP routes + dependency wiring (deps.py)
frontend/   Next.js (App Router) + TypeScript + Tailwind
.github/    CI: lint, format, tests and build on every push
```

## Prerequisites

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- Node.js 22+ and npm
- A free [Neon](https://neon.tech) Postgres database

## Getting started

### 1. Configure

```powershell
Copy-Item .env.example .env      # then edit .env
```

Set `DATABASE_URL` to your Neon connection string (use the direct, non-pooled one), with two edits:

- start: `postgresql://` → `postgresql+asyncpg://`
- end: `?sslmode=require&channel_binding=require` → `?ssl=require`

Set `JWT_SECRET` to a random string of at least 32 characters (it signs login sessions):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 2. Backend

```powershell
cd backend
uv sync                              # install dependencies into backend/.venv
uv run alembic upgrade head          # apply migrations: pgvector, tables, default categories
uv run python -m app.cli.create_user # create your login (password typed hidden, stored as a hash)
uv run uvicorn app.main:app --reload # http://localhost:8000  (API docs at /docs)
```

Forgot the password? `uv run python -m app.cli.create_user --reset`

### 3. Frontend (in a second terminal)

```powershell
cd frontend
npm install
npm run dev                          # http://localhost:3000
```

Log in, add your accounts on **Accounts**, then log spending on **Transactions**.

### 4. Git hooks (once per clone)

```powershell
uv run --project backend pre-commit install
```

Every commit then runs ruff, ESLint, Prettier and hygiene checks automatically.

## Checks

| What               | Command (from the folder shown)                              |
| ------------------ | ------------------------------------------------------------ |
| Backend tests      | `backend/` → `uv run pytest` (integration tests run in CI)   |
| Backend lint       | `backend/` → `uv run ruff check .` / `uv run ruff format .`  |
| Frontend lint      | `frontend/` → `npm run lint` / `npm run format`              |
| Frontend types     | `frontend/` → `npm run typecheck`                            |
| Everything at once | root → `uv run --project backend pre-commit run --all-files` |

Integration tests (Postgres repositories against a real database) need `INTEGRATION_DATABASE_URL`
pointing at a throwaway database; CI starts one automatically, so locally they are skipped.

## API (so far)

Money is sent as text (`"amount": "250.50"`) and returned as signed integer paise
(`"amount_paise": -25050`: negative = spent, positive = received). All `/api/*` routes except
`/api/db-check` and `/api/auth/login` need the login cookie.

| Method | Path                     | Purpose                                                                                                          |
| ------ | ------------------------ | ---------------------------------------------------------------------------------------------------------------- |
| GET    | `/health`                | Is the API process alive? (no database)                                                                          |
| GET    | `/api/db-check`          | Can we reach Neon? Returns DB time, Postgres version, pgvector                                                   |
| POST   | `/api/auth/login`        | Email + password → httpOnly session cookie                                                                       |
| POST   | `/api/auth/logout`       | Clear the session cookie                                                                                         |
| GET    | `/api/auth/me`           | The logged-in user                                                                                               |
| GET    | `/api/accounts`          | List accounts (`?include_archived=true` for all)                                                                 |
| POST   | `/api/accounts`          | Add an account                                                                                                   |
| PUT    | `/api/accounts/{id}`     | Edit / archive an account                                                                                        |
| GET    | `/api/categories`        | Default Indian categories (two-level tree)                                                                       |
| GET    | `/api/transactions`      | List with filters `date_from`, `date_to`, `account_id`, `category_id`, `q`, `page`, `page_size`; totals included |
| POST   | `/api/transactions`      | Add a transaction                                                                                                |
| GET    | `/api/transactions/{id}` | One transaction                                                                                                  |
| PUT    | `/api/transactions/{id}` | Edit a transaction                                                                                               |
| DELETE | `/api/transactions/{id}` | Delete a transaction                                                                                             |
| POST   | `/api/imports/preview`   | Multipart: `file`, `account_id`, optional `password`, `mapping` (JSON), `format_name`. What importing would do   |
| POST   | `/api/imports`           | Same fields + `include_possible_duplicates`. Imports the new rows; a new layout needs its `mapping` confirmed    |
| GET    | `/api/imports`           | Import history, newest first                                                                                     |
| POST   | `/api/imports/{id}/undo` | Delete an import's transactions (the history row stays, marked undone)                                           |
| GET    | `/api/rules`             | Category rules: yours first, then the built-in ones                                                              |
| POST   | `/api/rules`             | Add a rule (`pattern`, `match_type` contains/exact, `category_id`)                                               |
| DELETE | `/api/rules/{id}`        | Delete one of your rules                                                                                         |

## Statement import, in short

1. **Upload** on the Import page: pick the account, choose the file (a locked PDF asks for its
   password, which is used once in memory and never stored).
2. **Columns**: SpendSense finds the header row under the bank's preamble and guesses which column
   is the date, description and amount. You confirm once per bank layout; it is then saved and
   recognised by the header fingerprint next time.
3. **Preview**: every row with its category (from rules), payment method and status:
   _new_, _already imported_, _maybe typed in already_ (same account, day and amount as a
   hand-entered row), or _can't read_ (with the reason).
4. **Import**: new rows are added in one database transaction. Each row carries a fingerprint
   (account + date + amount + reference or description + nth identical row), and Postgres refuses
   a fingerprint twice, so re-importing a file, or an overlapping statement, adds 0 duplicates.

The file itself is never written to disk by SpendSense; account, card and phone numbers are masked
to the last 4 digits before anything is stored or shown.
