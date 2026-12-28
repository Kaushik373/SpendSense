# SpendSense

An AI personal finance companion for Indian users (₹, UPI, Indian bank statements).
Chat with your finances, auto-categorise statements, track budgets, goals and commitments, all built on
**agentic AI**: LangGraph agents that reach your data only through a **Model Context Protocol (MCP) server**.

> Status: **M0 · Setup** complete. See [CLAUDE.md](CLAUDE.md) for the full project brief and milestones.

## Repository layout

```
backend/    FastAPI + SQLAlchemy (async) + Alembic; later the MCP server and LangGraph agents (Python)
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

### 2. Backend

```powershell
cd backend
uv sync                              # install dependencies into backend/.venv
uv run alembic upgrade head          # apply database migrations (enables pgvector)
uv run uvicorn app.main:app --reload # http://localhost:8000  (API docs at /docs)
```

### 3. Frontend (in a second terminal)

```powershell
cd frontend
npm install
npm run dev                          # http://localhost:3000
```

The home page shows the live database status, read from Neon through FastAPI.

### 4. Git hooks (once per clone)

```powershell
uv run --project backend pre-commit install
```

Every commit then runs ruff, ESLint, Prettier and hygiene checks automatically.

## Checks

| What               | Command (from the folder shown)                           |
| ------------------ | --------------------------------------------------------- |
| Backend tests      | `backend/` → `uv run pytest`                              |
| Backend lint       | `backend/` → `uv run ruff check .` / `uv run ruff format .` |
| Frontend lint      | `frontend/` → `npm run lint` / `npm run format`           |
| Frontend types     | `frontend/` → `npm run typecheck`                         |
| Everything at once | root → `uv run --project backend pre-commit run --all-files` |

## API (so far)

| Method | Path            | Purpose                                                      |
| ------ | --------------- | ------------------------------------------------------------ |
| GET    | `/health`       | Is the API process alive? (no database)                      |
| GET    | `/api/db-check` | Can we reach Neon? Returns DB time, Postgres version, pgvector |
