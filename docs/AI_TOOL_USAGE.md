# AI Tool Usage

**Tool used:** Claude (Anthropic), via this chat/agentic coding session.

**How it was used:** Claude wrote the entire codebase in this session —
backend (FastAPI agent orchestrator, tool implementations, access control,
data loading, proactive-detection logic), frontend (HTML/CSS/JS chat console
and ops dashboard), deployment config, and this documentation — based on my
instructions and the supplied data pack. I directed the scope (customer +
internal chatbots, both stretch problems, tech stack choice delegated to
Claude), reviewed the resulting design decisions (authority-tier document
model, two-phase action confirmation, data-layer access control) as they were
proposed, and had Claude run its own verification along the way: unit-level
checks of the access-control logic (confirming a customer session cannot
read another account's agreement/orders/tickets or execute actions), the
full propose→confirm action flow, and an end-to-end mocked run of the chat
pipeline before wiring in a real API key.

I did not hand-write or independently verify the source code line-by-line
beyond reviewing the architecture and reading through the generated files;
the design decisions and trade-offs described in `docs/ARCHITECTURE.md` and
`docs/PRODUCT_NOTE.md` reflect choices made collaboratively during the
session, surfaced by Claude and confirmed by me.
