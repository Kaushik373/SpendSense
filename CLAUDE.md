# SpendSense: project brief for the coding agent

> Paste this whole file into Claude Code at the start of the project, or save it as `CLAUDE.md` in the repo root so it loads every session.
> It is the single source of truth for what we are building, why, and how you (the coding agent) should work.

---

## 1. Who I am and how to work with me

- I'm Kaushik, a fresher developer. This is my **personal portfolio project** to show I can build **agentic AI systems** (LLM agents, tool calling, MCP, LangGraph), not just a chatbot wrapper.
- **Explain as you go**, in simple beginner-friendly language. When you make a design choice, tell me what it is, why, and what the alternative was. I want to understand and own every part of the code.
- **Understanding gate (hard rule):** nothing moves forward until I clearly understand what the code does. After each step, explain what the code does, how the pieces connect, and why it is written that way, then wait for me to confirm I understand before starting the next step. If I have questions, answer them (with small examples if useful) before writing more code. Never pile up code I haven't understood.
- **Work one milestone at a time** (section 10). Start at **M0**. Do not start the next milestone until the current one's acceptance checks pass and I say go.
- At the start of each milestone: show me a short plan (files you'll create, steps), then build in small steps. After each step, tell me how to run or test it.
- Keep changes small and committed often with clear commit messages.
- Ask me before: adding a new paid service, adding a heavy dependency, changing the stack, or deleting anything.
- If something in this brief is wrong or outdated (e.g. a free-tier model name or limit changed), **check the current docs**, tell me, and propose a fix. Don't silently work around it.

---

## 2. What SpendSense is

SpendSense is an **AI personal finance companion for Indian users** (₹, UPI, Indian bank statements). It goes beyond a normal expense tracker: you can **chat with your finances** ("Where did my salary go this month?", "Can I afford a ₹80,000 laptop in March?"), and agents categorise statements, watch for problems, remember your goals and commitments, and nudge you.

Example questions it must answer from real data:
- Where did most of my salary go this month?
- Compare my spending with last month.
- How much can I realistically save every month?
- Am I spending too much on food delivery?
- Can I afford a particular purchase?
- What are my recurring expenses / subscriptions?

Headline features:
1. **Transaction tracking**: manual entry (form + chat quick add like "spent 250 on lunch") and **bank statement upload** (CSV / XLSX / PDF, including password-protected PDFs). Merchant detection, auto-categorisation, asks me when unclear, learns from my corrections.
2. **Conversational assistant**: natural-language chat that answers using backend tools, cites the transactions it used, and streams answers.
3. **Agentic intelligence**: spending analysis, budgets, savings goals, recurring/subscription detection, unusual spending alerts, personalised suggestions, what-if scenarios.
4. **Memory**: long-term memory of preferences and goals ("saving for a Goa trip in May").
5. **Commitment tracking**: when I say "I bought groceries, cooking at home this week", it remembers that as a commitment (category + date range), compares it with my actual spending, and nudges me if I break it ("You planned to cook this week but ordered in twice, ₹770").
6. **MCP server**: all finance capabilities exposed as an MCP server, used by the in-app agent *and* by any MCP client such as Claude Desktop.

---

## 3. Hard constraints (do not break these)

| Constraint | What it means for you |
|---|---|
| **Zero cost** | Only free tiers. No paid APIs, no paid hosting. Claude API may exist only as an optional config switch, never required. |
| **Very low-spec laptop** | No local LLMs (no Ollama, no local embeddings models), no heavy Docker stacks while developing. Run plain `uvicorn` and `npm run dev`. A Dockerfile may exist for others, but Docker must not be needed to develop. |
| **Data sources** | Manual entry and statement upload **only**. No SMS reading, no Account Aggregator, no email scraping, no bank APIs. |
| **MCP is mandatory** | The agent must reach data **only** through SpendSense's MCP server. This is the centrepiece of the portfolio. |
| **Backend does the math** | Every number (totals, averages, projections) comes from deterministic Python/SQL. The LLM never calculates. |
| **LLM sees data only via tools** | The agent has no DB connection and never receives the full transaction history. Tools return small, pre-aggregated results (max ~50 rows). |
| **Writes need confirmation** | Anything that changes data (add transaction, budget, goal, recategorise, save memory) creates a *pending action* and waits for my tap. |
| **Minimal data to the cloud LLM** | Statements are parsed in plain Python. Only short merchant strings and amounts go to the LLM. Mask account numbers to the last 4 digits, strip names. Free Gemini tier may use prompts for training, so test with fake data. |
| **Works without the LLM** | Dashboard, manual entry, budgets and imports still work if every LLM provider is rate-limited (rows become "Uncategorised"). |

---

## 4. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Backend | **Python 3.11+, FastAPI**, Pydantic v2, Uvicorn | Async; SSE for streaming chat. Use `uv` (or pip + venv) for dependencies. |
| Database | **PostgreSQL on Neon (free)** + **pgvector** | Nothing runs locally. Connection string in `.env`. |
| ORM / migrations | **SQLAlchemy 2.x (async)** + **Alembic** | Raw SQL allowed for analytics queries. |
| Agents | **LangGraph** | 3 graphs: chat, import, monitor. Postgres checkpointer. `interrupt()` for confirmations. |
| Tool layer | **MCP official Python SDK** (`mcp`, FastMCP style) | One server. Streamable HTTP for the in-app agent, stdio for Claude Desktop. Agent uses `langchain-mcp-adapters` (or equivalent) to load MCP tools. |
| LLM | **Gemini API free tier** (a current Flash model) primary, **Groq free tier** fallback, OpenRouter free models optional | Behind one adapter (LangChain chat model interface). Check current model names and limits before coding. |
| Embeddings | **Gemini embedding model** (free) | Cached in Postgres, so each merchant/memory is embedded once. |
| Scheduling | **APScheduler** inside FastAPI | No Redis, no Celery. |
| Statement parsing | pandas + openpyxl (CSV/XLSX), **pdfplumber** (PDF tables), **pikepdf** (password PDFs) | |
| Frontend | **Next.js (App Router) + TypeScript**, Tailwind, a simple chart lib (e.g. Recharts) | Streaming chat UI with in-chat cards (confirm, review list). |
| Auth | Single user: password login + session JWT (httpOnly cookie) | Secrets in `.env`, never committed. |
| Observability | **Langfuse Cloud free tier** | Trace every graph step, LLM call and tool call. |
| CI | **GitHub Actions** | Lint, tests, recorded-response graph tests, evals. |
| Tests | pytest, pytest-asyncio; Vitest/Playwright optional for frontend | |

---

## 5. Architecture

```
            ┌──────────────────┐   ┌────────────────────┐   ┌──────────────────────────┐
 Clients    │ Next.js web app  │   │ Your inputs        │   │ Claude Desktop (optional)│
            │ chat · add · up- │   │ manual entry,      │   │ same MCP tools via stdio │
            │ load · confirm   │   │ CSV/XLSX/PDF       │   └────────────┬─────────────┘
            └────────┬─────────┘   └─────────┬──────────┘                │
 Edge       ┌────────▼─────────┐   ┌─────────▼──────────┐                │
            │ FastAPI backend  │   │ Import pipeline    │                │
            │ login·REST·SSE   │   │ parse·dedupe·bg    │                │
            └────────┬─────────┘   └─────────┬──────────┘                │
 Agents     ┌────────▼─────────────────────────▼───────────────┐  ┌──────────────┐
 (LangGraph)│  Chat agent  │  Import agent  │  Monitor agent   │◄─►│ LLM adapter  │
            └────────┬─────────────────────────────────────────┘  │ Gemini→Groq  │
                     │ (agents have NO database access)            └──────────────┘
 Tool layer ┌────────▼──────────────────────────────────────────────────────────┐
            │  SpendSense MCP server: 10 read tools · 5 confirm-gated write     │
            │  tools · resources · prompts   (the ONLY door to money data)      │
            └────────┬──────────────────────────────────────────────────────────┘
 Domain     ┌────────▼──────────────────────────────────────────────────────────┐
            │ Deterministic services (pure Python, unit-tested): ledger &       │
            │ analytics · budgets & goals · recurring & anomaly · simulator ·   │
            │ category rules                                                    │
            └────────┬──────────────────────────────────────────────────────────┘
 Data       ┌────────▼───────────────────────┐ ┌──────────────┐ ┌──────────────┐
            │ Neon Postgres + pgvector       │ │ Local files  │ │ APScheduler  │
            │ ledger·rules·memory·checkpoints│ │ (deleted     │ │ daily jobs   │
            └────────────────────────────────┘ │ after import)│ └──────────────┘
                                               └──────────────┘
```

**Key idea:** the *domain services* hold all business logic and math. The *MCP server* is a thin, safe wrapper around them. The *agents* are MCP clients that decide which tools to call and phrase the answer. The REST API for dashboards/forms calls the same domain services directly (no LLM).

### 5.1 The three LangGraph graphs

**Chat agent**
```
load_context → agent (LLM) ⇄ MCP tools → ground_check → respond
write path:   agent proposes (write tool) → interrupt(): confirm card → resume → backend executes
```
- `load_context`: pulls relevant long-term memories (pgvector similarity) and active goals/commitments.
- Tool loop cap: 8 tool calls per turn.
- `ground_check`: every number in the draft answer must appear in (or be exactly derivable as a displayed figure from) tool outputs. Unmatched number → one retry, then remove the number.
- Streams tokens and tool progress to the UI via SSE.
- Handles quick add ("spent 250 on lunch" → `add_transaction` pending action).
- Conversation summarised after ~20 turns to stay inside free-tier limits.

**Import agent**
```
read file → [new layout?] LLM maps columns → interrupt(): confirm mapping → save bank_format
→ parse & normalise to paise → dedupe → rules → nearest merchant (embeddings) → LLM classify (one batch)
→ interrupt(): review list for unclear rows → save → learn rules from my answers → trigger monitor
```
- Cheap steps first; the LLM only sees what rules and embeddings can't handle.
- Statement text is **untrusted** (prompt injection): wrap as data, strict output schema, no real write tools.

**Monitor agent**
```
trigger (after import / daily via APScheduler) → detectors (plain code) → rank & dedupe → LLM explains → alerts
```
- Detectors: recurring-series finder, budget burn rate, z-score on category spend, duplicate charges, **commitment check**.
- The LLM only writes the explanation from detector output and cites transaction ids. It never decides what is anomalous.

### 5.2 LLM adapter
- One module returns a LangChain chat model for a given graph, chosen by config.
- Fallback chain: Gemini → Groq (→ OpenRouter) on rate-limit / error.
- Per-day call budget counter in the DB so we never blow the free tier.
- Model choice per graph is a setting, which enables the model-comparison evals in M9.

---

## 6. MCP server (the spine)

Built with the official MCP Python SDK. Each tool is a thin function: validate input (Pydantic) → call a domain service → return a small JSON result that **always includes** `period`, `transaction_ids` (or count + sample ids), and finished figures.

### Read tools (10)
| Tool | Returns |
|---|---|
| `get_spending_summary(period, group_by=category\|merchant)` | Totals with counts and ids |
| `compare_periods(period_a, period_b, group_by)` | Side by side, change in ₹ and % |
| `search_transactions(filters)` | Max 50 rows, account numbers masked |
| `get_cashflow(months)` | Income, spend, net per month |
| `get_budget_status()` | Spent, left, projected month-end per budget |
| `get_goal_progress()` | Saved, required monthly pace, on track or not |
| `list_recurring()` | Subscriptions/EMIs: amount, cadence, next date |
| `list_anomalies(status=open)` | Open alerts with evidence |
| `estimate_savings_capacity()` | Avg income − fixed commitments − typical variable spend |
| `simulate_scenario(purchase/raise/emi, ...)` | Month-by-month projection with assumptions |

### Write tools (5, all confirm-gated)
| Tool | Effect |
|---|---|
| `add_transaction` | Creates a pending transaction |
| `propose_budget` | Creates a pending budget action |
| `propose_goal` | Creates a pending goal action |
| `recategorise` | Pending; on approval also writes a merchant rule |
| `remember_preference` | Pending memory; type `preference` / `goal` / `commitment` (commitments carry category + date range) |

Write tools **never** write directly. They insert into `pending_actions` and return its id. In the app, the LangGraph graph `interrupt()`s and the UI shows a confirm card; on confirm, FastAPI resumes the run and the **backend** executes and logs to `audit_log`. In Claude Desktop, use MCP elicitation (or return a link to the confirm card). Pending actions expire after 24h.

### Resources and prompts
- Resources: `spendsense://profile`, `spendsense://categories`, `spendsense://goals`
- Prompts: `monthly_review`, `affordability_check`

### Transports
- Streamable HTTP (mounted in / beside the FastAPI app) for the in-app agent.
- stdio entry point (`python -m spendsense_mcp`) for Claude Desktop and MCP Inspector.
- Test with **MCP Inspector** before any agent exists.

---

## 7. Data model (PostgreSQL)

Money is **integer paise (`BIGINT`)** in the DB and `Decimal` in Python. Never floats. Dates in IST (`Asia/Kolkata`).

| Table | Key columns |
|---|---|
| `users` | id, email, password_hash, created_at |
| `accounts` | id, user_id, name, type (bank/card/cash/wallet), bank_name, last4 |
| `categories` | id, user_id (null = default), name, parent_id, kind (expense/income/transfer) |
| `merchants` | id, canonical_name, default_category_id, embedding (vector) |
| `merchant_aliases` | id, merchant_id, raw_text, embedding |
| `transactions` | id, user_id, account_id, date, amount_paise (signed: −spend, +income), description_raw, merchant_id, category_id, payment_method (UPI/card/cash/netbanking/other), note, source (manual/chat/import), import_id, dedupe_hash, created_at |
| `imports` | id, user_id, filename, bank_format_id, status, row_counts, created_at |
| `bank_formats` | id, bank_name, file_type, header_signature, column_mapping (JSON) |
| `category_rules` | id, user_id, pattern, match_type, category_id, merchant_id, learned_from |
| `budgets` | id, user_id, category_id, amount_paise, period (monthly), start_date |
| `goals` | id, user_id, name, target_paise, target_date, saved_paise |
| `recurring_series` | id, user_id, merchant_id, amount_paise, cadence, next_date, status |
| `alerts` | id, user_id, type, severity, evidence (JSON incl. transaction_ids), explanation, status |
| `pending_actions` | id, user_id, tool_name, payload (JSON), status (pending/confirmed/declined/expired), thread_id, expires_at |
| `user_memories` | id, user_id, type (preference/goal/commitment/fact), text, embedding, category_id, start_date, end_date, active |
| `audit_log` | id, user_id, actor (user/agent), action, before/after (JSON), created_at |
| `llm_usage` | date, provider, calls, tokens (for the daily budget) |

Plus LangGraph's checkpointer tables (created by its setup call) and an embeddings cache.

---

## 8. Folder structure (monorepo)

```
spendsense/
├── CLAUDE.md                  # this brief
├── README.md
├── .env.example               # all env vars, no secrets
├── .github/workflows/ci.yml
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   │   ├── main.py            # FastAPI app, routers, lifespan (scheduler, MCP mount)
│   │   ├── config.py          # pydantic-settings, reads .env
│   │   ├── db.py              # async engine/session
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic request/response models
│   │   ├── api/               # REST routers: auth, transactions, imports, budgets, goals, chat (SSE), actions
│   │   ├── services/          # DETERMINISTIC domain logic: ledger, analytics, budgets, goals,
│   │   │                      #   recurring, anomaly, simulator, rules, memory, money (paise helpers)
│   │   ├── importers/         # csv_xlsx.py, pdf.py, normalise.py, dedupe.py, masking.py
│   │   ├── mcp_server/        # server.py, tools_read.py, tools_write.py, resources.py, prompts.py, __main__.py (stdio)
│   │   ├── agents/
│   │   │   ├── llm.py         # LLM adapter + fallback + daily budget
│   │   │   ├── chat_graph.py
│   │   │   ├── import_graph.py
│   │   │   ├── monitor_graph.py
│   │   │   ├── grounding.py
│   │   │   └── prompts/       # system prompts as files
│   │   ├── scheduler.py       # APScheduler jobs
│   │   └── observability.py   # Langfuse setup
│   ├── tests/
│   │   ├── unit/              # services, parsers, simulator
│   │   ├── mcp/               # tool contract tests
│   │   ├── graphs/            # replay recorded LLM responses (no API calls in CI)
│   │   └── fixtures/          # fake statements, seeded fake user
│   └── evals/                 # ~50 questions + expected tools/numbers, runner, model comparison
├── frontend/
│   ├── package.json
│   └── src/app/               # (auth), dashboard, transactions, import, budgets, goals, chat, settings/memory
│       └── components/        # ChatStream, ConfirmCard, ReviewList, Charts, TransactionForm
└── scripts/
    ├── seed_fake_user.py      # realistic fake Indian data for demos/evals
    └── backup.sh              # pg_dump to laptop
```

---

## 9. Environment variables (`.env.example`)

```
DATABASE_URL=postgresql+asyncpg://...neon.tech/spendsense
JWT_SECRET=change-me
APP_PASSWORD_HASH=...
GEMINI_API_KEY=
GROQ_API_KEY=
OPENROUTER_API_KEY=          # optional
LLM_PRIMARY=gemini
LLM_FALLBACKS=groq
LLM_DAILY_CALL_BUDGET=300
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
UPLOAD_DIR=./data/uploads
TZ=Asia/Kolkata
```

---

## 10. Milestones

Each milestone ends in something demoable. M0–M3 have **no AI on purpose**: the agent is only as good as the tools and data beneath it. Times are rough, assuming a few evenings a week (~3–4 months total). **M6 is the first shippable checkpoint.**

### M0 · Setup (3–4 days)
- Build: GitHub repo + monorepo layout above, FastAPI skeleton with `/health`, Next.js skeleton, Neon DB connected, Alembic initialised, `.env.example`, pre-commit (ruff, black/ruff-format, eslint/prettier), GitHub Actions running lint + tests. Get free API keys (Gemini, Groq, Langfuse) and note them in `.env` (not committed).
- Done when: a push runs CI green, and a Next.js page shows data read from Neon via FastAPI.

### M1 · Ledger (1 week)
- Build: schema (paise), default Indian categories, accounts, manual add/edit/delete transaction form, transaction list with filters (date, category, account, search), password login.
- Done when: I can log a week of my real spending by hand; unit tests cover money helpers and ledger service.

### M2 · Statement import (1–2 weeks)
- Build: CSV/XLSX parser with a saved column mapping for my bank, PDF via pdfplumber, password PDFs via pikepdf (password never stored), normalisation to paise, dedupe (date + amount + reference hash), import history, rule-based categorisation, masking, delete files after import.
- Done when: three months of my statements import with no duplicates; re-importing the same file adds 0 rows.

### M3 · Analytics (1–2 weeks)
- Build: domain services for summaries, period comparison, cashflow, recurring detection, budgets, goals, savings capacity; full unit tests with fixed fixtures; dashboard charts.
- Done when: tests pass and the dashboard shows my monthly breakdown, budgets and recurring payments.

### M4 · MCP server (1 week)
- Build: the 10 read tools, 3 resources, 2 prompts over the domain services; stdio + HTTP transports; tool contract tests; Claude Desktop config snippet in README.
- Done when: MCP Inspector (and Claude Desktop if available) answers "what did I spend on food last month?" with my real numbers.

### M5 · Chat agent (2 weeks)
- Build: LLM adapter (Gemini → Groq fallback, daily budget), LangGraph chat graph using MCP tools, `ground_check`, Postgres checkpointer, SSE streaming chat UI showing tool progress and "based on N transactions" links, Langfuse tracing.
- Done when: 10 test questions get correct, cited answers; killing Gemini (bad key) falls back to Groq.

### M6 · Confirmed actions (1 week)
- Build: the 5 write tools, `pending_actions`, `interrupt()`/resume, confirm cards in chat, chat quick add, budget and goal setting, audit log, 24h expiry.
- Done when: "spent 250 on lunch" and "set a ₹6,000 food delivery budget" both work **only** after I tap confirm; decline writes nothing.

### M7 · Import agent (1–2 weeks)
- Build: LLM column mapping for unknown bank layouts (confirmed once, saved to `bank_formats`), categoriser pipeline rules → embeddings → one batched LLM call, review list for unclear rows, learning rules from my answers, prompt-injection hardening.
- Done when: a second bank's statement imports after one confirmation, and my corrections stick next month.

### M8 · Memory and alerts (1–2 weeks)
- Build: long-term memories with pgvector (viewable/deletable in settings), commitments with category + date range, monitor graph with detectors (recurring, burn rate, z-score, duplicates, **commitment check**), alert feed, APScheduler daily run, `simulate_scenario`.
- Done when: an import surfaces a new subscription alert; breaking a "cook at home this week" commitment triggers a nudge; "can I afford X?" returns a projection with assumptions.

### M9 · Evals and showcase (1–2 weeks)
- Build: ~50-question eval set over a seeded fake user (checks correct tools called + numbers match), run per model in CI, model comparison table, recorded-response graph tests, Langfuse dashboards, README with architecture diagram, 3-minute demo video, optional free deploy (e.g. Vercel Hobby + Neon with fake data).
- Done when: the repo is public and a stranger can understand it, run it, and see the eval results.

---

## 11. Coding rules

- **Money:** paise integers + `Decimal`. Format as ₹ with Indian grouping (₹1,23,456) only at the edges.
- **Layering:** API routes and MCP tools are thin; logic lives in `services/`. Agents never import `db.py` or models.
- **Decoupled design (LLD principles):** everything we build must be loosely coupled and follow good low-level design:
  - **SOLID:** single responsibility per class/module; open for extension, closed for modification; small focused interfaces; depend on abstractions, not concrete classes.
  - **Depend on interfaces:** services talk to storage through repository interfaces (e.g. `TransactionRepository`), LLM providers through one adapter interface, and parsers through a common `StatementParser` interface, so any implementation can be swapped (Gemini ↔ Groq, CSV ↔ PDF, Postgres ↔ in-memory fake for tests) without touching callers.
  - **Dependency injection:** pass dependencies in (constructor args / FastAPI `Depends`), don't create them inside functions. This keeps every piece unit-testable on its own.
  - **Use design patterns where they fit, and name them:** e.g. Strategy (parsers, categorisers, detectors), Adapter (LLM providers), Repository (data access), Factory (picking a parser/model from config), Chain of Responsibility (rules → embeddings → LLM categoriser). Don't add a pattern just for show.
  - **No hidden global state**, no circular imports, and each layer only knows the layer directly beneath it.
  - When I make a design choice, explain which principle or pattern it follows and what coupling it avoids.
- **Types everywhere:** Python type hints + Pydantic; TypeScript strict mode.
- **Tests first for services:** every domain service gets unit tests with fixed fixtures before it is exposed as a tool.
- **No real API calls in CI:** graph tests replay recorded LLM responses.
- **Security:** never log full statement text or account numbers; mask to last 4; secrets only in `.env`; treat file content as untrusted.
- **Errors:** tools return structured errors the agent can explain; LLM failures degrade gracefully (never crash a request).
- **Prompts in files**, versioned, not buried in code.
- **Small commits**, conventional messages (`feat:`, `fix:`, `test:`...). Update README when a milestone completes.

---

## 12. First task for you

Start **M0**. Before writing code:
1. Confirm you've understood this brief in 5–6 bullet points.
2. Check the current names/limits of the Gemini free-tier chat and embedding models, Groq free models with tool calling, and the current MCP Python SDK / LangGraph / langchain-mcp-adapters versions. Tell me what you found.
3. Show me the M0 plan as a checklist, and explain each tool we're installing in one line.

Then build M0 step by step, telling me how to run and verify each step.
