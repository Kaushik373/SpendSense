# SpendSense

An AI personal finance companion for Indian users (₹, UPI, Indian bank statements).
Chat with your finances, auto-categorise statements, track budgets, goals and commitments, all built on
**agentic AI**: LangGraph agents that reach your data only through a **Model Context Protocol (MCP) server**.

> Status: **M1 · Ledger** complete (login, accounts, categories, manual transactions with filters). See [CLAUDE.md](CLAUDE.md) for the full project brief and milestones.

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
