# Architecture Note

## Model backend

Two backends are supported, selected via `LLM_PROVIDER` in `.env`:

- **Anthropic** (default): Claude via the Messages API, tool use.
- **Ollama**: a free local model, added as a fallback so the project is
  runnable without a funded API key. Both backends share the same
  access-control-enforcing tool dispatch (`agent/tool_dispatch.py`) — only
  the "talk to the model" plumbing (`agent/orchestrator.py` vs
  `agent/ollama_backend.py`) differs, so permission behavior is identical
  regardless of which model answers. Local models are noticeably less
  reliable at multi-step tool use than Claude; this exists for development
  and demo purposes, not as a production recommendation.

## Agent design

One agent core (Claude via the Anthropic Messages API, tool use), driven by
two persona system prompts — `customer` and `internal` — selected per
session role. Rather than building two separate bots, the same tool set and
reasoning loop serves both; what changes is (a) which tools are exposed
(customers never see `propose_action`/`confirm_action`), (b) how tool calls
are scoped (a customer session is pinned to one `account_id` server-side),
and (c) the behavioral instructions (customers get told "I'll escalate this,"
internal staff get told "I can propose this action for your confirmation").

This kept the reasoning logic — source precedence, escalation judgment,
confidence handling — in one place instead of drifting between two prompts,
while still giving each audience a materially different experience.

The loop itself (`agent/orchestrator.py`) is a standard tool-use loop: send
messages + tool schemas, execute any `tool_use` blocks against the data
layer, feed `tool_result`s back, repeat until the model stops calling tools
(capped at 8 round-trips per turn as a runaway guard). Full message history
(including intermediate tool blocks) is kept per session so a `propose_action`
in one turn and the user's "yes, go ahead" in the next turn stay linked via
the `pending_action_id`.

## Tool design

Five tools, covering the three required categories plus a split for clarity:

| Tool | Category | Notes |
|---|---|---|
| `search_documents` | Document search/retrieval | BM25 keyword search over a hand-chunked, metadata-tagged corpus (see below) |
| `query_operational_data` | Structured-data lookup | Get/list account, order, ticket records |
| `calculate` | Structured-data calculation | Generic time-delta/percentage math only |
| `propose_action` | State-changing action (step 1) | Validates + previews, never executes |
| `confirm_action` | State-changing action (step 2) | Only this call persists anything, and only with `confirm=true` |

**Why split calculation from lookup, and propose from confirm:** two design
choices worth calling out.

1. `calculate` deliberately knows *no business rules* — it can compute
   "minutes between two timestamps" but has no concept of "250 rupee fee" or
   "2-hour threshold." Those numbers live only in the documents, and a
   customer agreement can override them. If the fee logic were hardcoded in a
   tool, a contract override would require a code change instead of "the
   agent reads the contract" — which is both a maintenance risk and, more
   importantly, exactly the kind of confident-but-wrong behavior the
   assessment is testing for. The trade-off is that correctness now depends
   on the model actually retrieving and applying the right clause every time;
   the system prompt and tool descriptions are written to force that
   retrieve-then-compute order.

2. The action tool is two calls, not one with a `confirm` flag, so that
   "propose" and "execute" are structurally different operations rather than
   one call with a bit the model could flip on its own. `propose_action`
   *cannot* execute anything under any input; `confirm_action` requires a
   `pending_action_id` that only exists because a prior `propose_action` ran.
   This means the confirmation requirement is enforced by the shape of the
   API, not just by an instruction the model could ignore under pressure.

## Document and structured-data handling

**Documents** (`data/documents.py`): the six supplied PDFs are transcribed
into section-level chunks, each tagged with `doc_type`, `status`
(CURRENT/DEPRECATED), `authority_tier` (0–9, see below), `account_id` (set
only for the two customer agreements), and `effective_date`. Retrieval is
BM25 keyword search (`rank_bm25`) rather than embeddings — the corpus is six
short documents, so keyword ranking is both sufficient and more auditable
than a vector index would be for a corpus this size, and it avoids an
embedding-model dependency for what's a small, static set of documents.

**Structured data** (`data/loader.py`): read live from the supplied xlsx on
every call (via a cached `pandas` load, invalidated with `reload_workbook()`
if needed) rather than hardcoded — the assessment notes other records from
the same pack may be used to test the system, so nothing here assumes the
specific example IDs.

## Source reliability and conflict handling

Every document chunk carries an `authority_tier`:

```
0 = signed customer agreement   (highest — overrides everything for that account)
1 = current policy / SOP        (the default rule)
2 = current product docs        (plan capabilities, known issues)
3 = deprecated policy           (must never be used as current truth)
9 = historical ticket resolution (context only — may be factually wrong)
```

This is enforced two ways, not just described in a prompt: (a) the retrieval
tool returns the tier as structured metadata on every chunk, so the model
can't miss it, and (b) the system prompt gives an explicit precedence
ordering and instructs the model to disregard tier-3 (deprecated) content and
never cite tier-9 (historical) content as policy. The included dataset is
deliberately adversarial here — e.g. two closed tickets
(`TKT-450`, `TKT-451`) contain `historical_resolution` notes that are simply
wrong against current docs (a stale 3,000-row bulk-upload limit vs. the
current 5,000-row limit; a flat 250 fee applied to Northstar despite
Northstar's contract waiving it entirely) — so this is exercised by the
supplied data, not just a hypothetical.

For genuine ambiguity (e.g. carrier-fault status unknown, or two current
sources disagree in a way precedence doesn't resolve), the instruction is to
say so and escalate rather than guess — this is stated directly in the SOP
document itself ("do not promise a credit when carrier fault... is unknown")
and reinforced in the system prompt.

## Major technical trade-offs

- **BM25 over embeddings** for retrieval: simpler, no model download, fully
  auditable ranking — appropriate for six short documents; would not scale to
  a large real corpus without adding a semantic layer.
- **Keyword-heuristic severity inference** in the proactive-detection module
  (`insights/proactive.py`) rather than an LLM call per ticket: fast, free,
  and deterministic for the dashboard, at the cost of being cruder than what
  the chat agent itself does when reasoning about a specific ticket
  (disclosed in the architecture, not hidden).
- **In-memory session/history/action store**: appropriate for a mocked
  single-process demo; a production version would need a real database and
  real auth (JWT/OAuth) in place of the mocked login screen.
- **One process serving API + static frontend**: minimizes what needs to be
  hosted for the assessment; a larger app would likely split these.
- **Vanilla JS frontend, no build step**: faster to build and host for this
  scope; a production UI would likely move to a framework for state
  management as features grow.
