# SpendSense

An AI personal finance companion for Indian users (₹, UPI, Indian bank statements).
Chat with your finances, auto-categorise statements, track budgets, goals and commitments, all built on
**agentic AI**: LangGraph agents that reach your data only through a **Model Context Protocol (MCP) server**.

> Status: **M0 · Setup** in progress. See [CLAUDE.md](CLAUDE.md) for the full project brief and milestones.

## Repository layout

```
backend/    FastAPI + SQLAlchemy + Alembic + MCP server + LangGraph agents (Python)
frontend/   Next.js (App Router) + TypeScript + Tailwind
scripts/    helper scripts (fake data seeding, backups)
```

## Getting started

Setup instructions are added as each part is built.

1. Copy `.env.example` to `.env` and fill in the values.
