# ParcelPilot AI Support

An AI support system for ParcelPilot, a B2B logistics platform. Ships **both**
a customer-facing chatbot and an internal support/operations chatbot in one
app, plus a proactive "ops radar" dashboard.

Built for the CalQuity AI Engineer first-round assessment.

## What's here

- **Agent**: Claude (Anthropic API) with 5 tools — document search, structured
  data lookup, calculation, and a 2-step confirm-before-execute action tool.
- **Access control**: enforced in the data layer (`backend/app/data/`), not
  just the system prompt — a customer session physically cannot fetch another
  account's orders, tickets, or agreement.
- **Source-of-truth handling**: every document chunk is tagged with an
  authority tier (signed agreement > current policy/SOP > product docs >
  deprecated > historical-ticket-context-only), so the agent can resolve
  conflicts (e.g. a deprecated policy, or a contract override) deliberately.
- **Ops radar**: proactive detection of SLA breaches, known-issue matches, and
  recurring problems across open tickets (`backend/app/insights/`).
- **Frontend**: a single-page chat console (vanilla HTML/CSS/JS, no build
  step) that shows which tool the agent used for every reply.

See `docs/ARCHITECTURE.md` and `docs/PRODUCT_NOTE.md` for the reasoning
behind these choices.

## Quick start (local)

Requirements: Python 3.11+, and **either** an Anthropic API key **or**
[Ollama](https://ollama.com) installed locally (free, no key needed).

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
```

Then edit `.env` for whichever backend you're using:

**Option A — Anthropic API** (best tool-use reliability): paste your
`ANTHROPIC_API_KEY` in. `LLM_PROVIDER=anthropic` is already the default.

**Option B — free local model via Ollama** (no cost, no API key): install
Ollama, run `ollama pull llama3.1` (or another tool-calling-capable model —
qwen2.5 and mistral-nemo also work), then set in `.env`:
```
LLM_PROVIDER=ollama
OLLAMA_MODEL=llama3.1
```
Tool-use reliability with local models is noticeably weaker than Claude —
expect more missed or malformed tool calls. This exists as a genuine $0
fallback so the project is runnable without a paid key, not as a
recommendation for production use.

```bash
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** — the FastAPI app serves the frontend directly
(no separate frontend server needed).

Log in as:
- **Customer**, pick an account (e.g. Northstar Logistics / ACCT-001), to try
  the customer-facing bot.
- **Support Agent** or **Manager** for the internal bot (broader access;
  manager required to approve service credits above INR 1,000).

Click "Ops radar" (internal roles only) for the proactive issue-detection view.

## Running with Docker

```bash
docker build -t parcelpilot .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=sk-ant-... parcelpilot
```

## Deploying

- **Render**: `render.yaml` is included — connect the repo, set the
  `ANTHROPIC_API_KEY` env var in the dashboard, deploy.
- **Railway / Heroku-style**: `Procfile` is included.
- Any other host that can run a Dockerfile or a Python web process will work
  the same way — the app is a single FastAPI process serving both the API and
  the static frontend, so there's nothing else to stand up.

## Project layout

```
backend/
  app/
    main.py                 FastAPI app: /api/login, /api/chat, /api/insights
    agent/
      orchestrator.py         Provider router (Anthropic default, or Ollama)
      ollama_backend.py        Free local-model backend (fallback, no API key)
      tool_dispatch.py         Shared tool dispatch used by both backends
      tools_schema.py          Tool JSON schemas sent to the model
      system_prompts.py        Persona system prompts (customer vs internal)
    data/
      documents.py             Corpus + authority-tier metadata
      retrieval.py              BM25 document search
      loader.py                 Reads accounts/orders/tickets from the xlsx
      calculations.py            Generic time/number math tool
      access_control.py          Session/role model + permission checks
      actions.py                 Mocked state-changing actions (2-phase confirm)
    insights/
      proactive.py               SLA-breach / known-issue / recurrence detection
data_pack/                  the supplied source documents (read at runtime)
frontend/                  vanilla JS chat console + ops radar dashboard
docs/                       architecture note, product note
```

## Data note

Everything is read live from `data_pack/ParcelPilot_Assessment_Data.xlsx` and
the 6 supplied PDFs (transcribed into `backend/app/data/documents.py` with
structured metadata) — nothing is hardcoded to the example order/ticket IDs,
so swapping in different records from the same source pack should work
unchanged.
