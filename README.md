# Self-Correcting Text-to-SQL Agent

Ask natural-language questions about a SQLite database. The agent — built with
**LangGraph**, **LangChain** and **FastAPI** — writes SQL, validates it
deterministically, executes it on a read-only connection, and **repairs its own
mistakes** by feeding errors back to the LLM.

## How it works

```
START → load_schema → generate_sql → validate_sql ── ok ──→ execute_sql ── ok ──→ answer → END
                          ▲                 │                    │
                          │                 └─ error ────────────┘
                          └──────────── retry (< max attempts) ──┘
                                              attempts exhausted → fail → END
```

**The self-correction loop:** every failed check (parse error, non-SELECT
statement, unknown table/column, SQLite runtime error, empty result) is
recorded in an `error_history`. On the next attempt the full history — failed
SQL plus error messages — is part of the prompt, so the LLM can fix the exact
problem. After `TEXT2SQL_MAX_ATTEMPTS` (default 3) the agent gives up honestly
and reports the last error.

**Where reliability comes from:**

| Layer | Mechanism |
|---|---|
| Prompt | Full schema (tables, columns, FKs, sample rows) + strict output format |
| Deterministic validation | `sqlglot` parse, single-SELECT whitelist, table/column existence checks |
| Execution guardrails | Read-only SQLite URI, query timeout via progress handler, row cap |
| Feedback loop | Error history replayed to the LLM, max-attempt budget, honest failure |

## Quickstart

```bash
cd text2sql-agent
python3 -m venv .venv
source .venv/bin/activate

# core dependencies (LangGraph, FastAPI, sqlglot, ...)
pip install -e ".[dev]"

# install ONE provider package matching your TEXT2SQL_MODEL
pip install -e ".[groq]"         # or .[openai] / .[anthropic] / .[ollama]

# configure
cp .env.example .env              # then set your API key (e.g. GROQ_API_KEY) + model

# run (the demo database is seeded automatically on first start)
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 for the chat UI, or http://127.0.0.1:8000/docs for
the OpenAPI docs.

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `TEXT2SQL_MODEL` | `groq:openai/gpt-oss-120b` | Provider-agnostic model string (`provider:model`) |
| `GROQ_API_KEY` | — | Groq API key (loaded from `.env` or environment) |
| `TEXT2SQL_GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Groq OpenAI-compatible base URL (used on OpenAI-client fallback) |
| `TEXT2SQL_TEMPERATURE` | `0.0` | LLM temperature (keep low for SQL) |
| `TEXT2SQL_DATABASE_PATH` | `data/store.db` | SQLite database file |
| `TEXT2SQL_MAX_ATTEMPTS` | `3` | Self-correction budget |
| `TEXT2SQL_ROW_LIMIT` | `100` | Max rows returned per query |
| `TEXT2SQL_QUERY_TIMEOUT_SECONDS` | `10` | Query time budget |

Any provider supported by LangChain's `init_chat_model` works — swap
`TEXT2SQL_MODEL` (e.g. `groq:openai/gpt-oss-120b`, `groq:openai/gpt-oss-20b`,
`groq:qwen/qwen3.8-27b`, `openai:gpt-4o-mini`, `anthropic:claude-sonnet-4-5`,
`ollama:llama3.1`) and install the matching package. No code changes.

## Demo database

A deterministic digital music store (Chinook-style): `genres`, `artists`,
`albums`, `tracks`, `employees`, `customers`, `invoices`, `invoice_items` —
with realistic foreign keys for joins. Re-seed anytime with:

```bash
python data/seed.py            # or: python data/seed.py path/to/custom.db
```

Point `TEXT2SQL_DATABASE_PATH` at any SQLite file to use your own data.

## API

### `POST /api/query`

```bash
curl -X POST http://127.0.0.1:8000/api/query \
  -H 'Content-Type: application/json' \
  -d '{"question": "Which genre has the most tracks?"}'
```

```json
{
  "question": "Which genre has the most tracks?",
  "answer": "Rock is the most common genre with 84 tracks.",
  "sql": "SELECT g.name, COUNT(*) AS n FROM tracks t JOIN genres g ...",
  "columns": ["name", "n"],
  "rows": [{"name": "Rock", "n": 84}],
  "row_count": 1,
  "truncated": false,
  "attempts": 2,
  "failed": false,
  "error_trace": [
    {"stage": "validate", "sql": "SELECT ... FROM track ...", "error": "Unknown table 'track'. ..."}
  ]
}
```

The `error_trace` makes the self-correction visible: you can watch the agent
fail and fix itself.

### `GET /api/schema`

Reflected schema (tables, columns, types, foreign keys, sample rows).

## Safety

- The database is opened with `mode=ro` — even a bypassed validation cannot
  write anything.
- Only single `SELECT` statements pass validation (sqlglot whitelist).
- Queries are time-boxed and row-capped.
- Try asking it to "delete all customers" and watch it refuse / fail safely.

## Testing

```bash
pytest                      # deterministic layers: validation + execution
python scripts/eval.py      # end-to-end eval set (requires a live LLM)
```

## Project structure

```
text2sql-agent/
├── app/
│   ├── main.py              # FastAPI app, lifespan seeding, chat UI
│   ├── config.py            # pydantic-settings (TEXT2SQL_* env vars)
│   ├── agent/
│   │   ├── graph.py         # LangGraph wiring + retry routing
│   │   ├── state.py         # AgentState (question, sql, error_history, ...)
│   │   ├── nodes.py         # load_schema / generate / validate / execute / answer / fail
│   │   ├── validation.py    # sqlglot parse + whitelist + schema checks
│   │   ├── execution.py     # read-only, time-boxed SQLite execution
│   │   ├── schema.py        # schema reflection + prompt serialization
│   │   └── prompts.py       # generation / correction / answer prompts
│   ├── api/routes.py        # POST /api/query, GET /api/schema
│   └── static/index.html    # chat UI (vanilla JS)
├── data/seed.py             # demo music-store database
├── tests/                   # unit tests + eval_questions.yaml
└── scripts/eval.py          # end-to-end evaluation runner
```

## Ideas for later

- Schema RAG: embed table docs + few-shot examples, retrieve per question
  (useful when the database has many tables)
- Conversation memory: follow-ups like "now group by year"
- Semantic layer / business-term glossary injected into the prompt
- Streaming the correction trace via SSE as it happens
