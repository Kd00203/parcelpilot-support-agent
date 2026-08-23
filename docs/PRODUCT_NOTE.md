# Product Note

## Which additional client problem I chose, and how

I built **both**, but leaned harder into **Problem 2 (trust and reliability)**
since it's foundational to whether Problem 1's output is even usable — an ops
team won't act on a "proactive" alert feed it doesn't trust.

**Problem 2 — trust and reliability**: handled structurally, not just with
prompt wording. Every retrieved document carries a machine-readable authority
tier (agreement > policy/SOP > product docs > deprecated > historical
context), access control is enforced in the tool layer so a wrong model
decision can't leak data across accounts, and state-changing actions require
a real two-step confirm rather than a single flag the model could set itself.
The included historical tickets with wrong resolutions are exactly the kind
of thing that erodes trust if surfaced uncritically — the agent is instructed
to recognize and flag them as *possibly wrong past guidance*, not policy.

**Problem 1 — proactive issue detection**: the "Ops radar" view
(`/api/insights`) scans open tickets and surfaces, without anyone having to
ask: SLA breaches and at-risk tickets (using the *correct* per-account SLA,
agreement override or policy default), matches to known product issues
(KI-208, KI-211), recurring problems for the same account, and — flagged
distinctly — tickets where a past resolution for the same issue conflicts
with current documentation. It's heuristic (keyword-based severity
inference) and says so; it's meant to prioritize a human's attention, not to
auto-decide anything.

## What else I'd build next, prioritized

1. **Real embeddings + a larger corpus.** BM25 works well for six documents;
   it will not hold up once ParcelPilot has hundreds of policy pages, dozens
   of customer agreements, and a real ticket history. This is the first thing
   that breaks at real scale, so it's first priority.
2. **An actual audit log surfaced to the user**, not just to me in the tool
   trace. Every answer that touches money or SLAs should show its citations
   (which document, which clause, what tier) in the chat UI itself, not just
   in a collapsible dev-facing tool panel — this is the single highest-
   leverage trust feature for a finance/logistics context and I'd build it
   before almost anything else.
3. **Real auth + persistent storage.** The mocked login and JSON-file action
   store are fine for a demo; a real deployment needs actual account auth
   (so a customer can't type any account_id) and a real database for
   escalations/tickets/tasks with proper history, not a single JSON blob.
4. **LLM-based severity/clustering for the ops radar**, replacing the
   keyword heuristic, once there's enough ticket volume that keyword rules
   stop generalizing (they already would miss a "shipment creation broken"
   ticket phrased unusually).
5. **A feedback loop from resolved historical tickets back into the
   document corpus** — right now stale/wrong historical resolutions are
   just flagged at answer time; a real system should let ops mark a
   historical resolution as "confirmed wrong" so it stops being retrieved
   as context at all.
6. **Multi-turn escalation workflows** — right now an escalation is a single
   mocked record; real ops workflows need routing (which team, which
   priority queue), SLA clocks starting on the escalation itself, and a
   status the customer can check back on.

## What I intentionally left out of this submission

- Real authentication (mocked role/account picker instead).
- A production database (JSON file + in-memory dict instead — fine for a
  single-process demo, not for concurrent users or a restart-safe store).
- Embeddings-based retrieval (BM25 is adequate and simpler at this corpus
  size — see architecture note).
- Broad automated test coverage. `backend/tests/test_tools.py` covers the
  parts that must never regress (access-control enforcement, the
  propose→confirm action flow, manager-approval gating), but the retrieval
  ranking, calculation edge cases, and the insights heuristics are only
  manually verified, not covered by tests yet.
- Streaming responses in the chat UI (single request/response per turn,
  which is simpler but means the user waits for the full tool-use loop to
  finish before seeing anything).

## Metric I'd use to judge usefulness

**Percentage of customer-facing conversations resolved without human
escalation, at a target accuracy** (i.e. not just "resolved," but "resolved
and later confirmed correct against policy" — a wrong resolution is worse
than an escalation). I'd track it alongside escalation rate specifically so
the two can't be gamed against each other: a system that escalates
everything has a great accuracy rate and a useless resolution rate; a
system that resolves everything but gets contract overrides wrong is
actively harmful. The real target is the pair, tracked together, not either
number alone.
