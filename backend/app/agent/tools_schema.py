TOOLS = [
    {
        "name": "search_documents",
        "description": (
            "Search ParcelPilot's policy/agreement/SOP/product-documentation corpus "
            "by keyword. Returns ranked chunks, each tagged with authority_tier, "
            "status (CURRENT/DEPRECATED), and account_id (set only for customer "
            "agreements). ALWAYS check authority_tier and status before relying on "
            "a result -- a signed customer agreement (tier 0) overrides current "
            "policy/SOP (tier 1), which overrides product docs (tier 2). Never treat "
            "a DEPRECATED document as current truth. Results are already scoped to "
            "what this session is allowed to see."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query."},
                "top_k": {"type": "integer", "description": "Max results to return.", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "query_operational_data",
        "description": (
            "Look up or list ParcelPilot's structured operational data: accounts, "
            "orders, and tickets. Access is scoped server-side to this session -- "
            "a customer session will only ever receive its own account's records, "
            "regardless of what entity_id is requested. Historical ticket "
            "'historical_resolution' fields are past agent notes and may be "
            "factually WRONG; never treat them as current policy."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "entity_type": {
                    "type": "string",
                    "enum": ["account", "order", "ticket", "orders_for_account", "tickets_for_account"],
                },
                "entity_id": {
                    "type": "string",
                    "description": "Required for account/order/ticket lookups (e.g. 'ORD-1001'). "
                    "For orders_for_account/tickets_for_account, pass the account_id.",
                },
                "status_filter": {
                    "type": "string",
                    "description": "Optional status filter for tickets_for_account (e.g. 'open').",
                },
            },
            "required": ["entity_type"],
        },
    },
    {
        "name": "calculate",
        "description": (
            "Generic time/number calculations needed to apply a policy rule you've "
            "already retrieved (e.g. minutes since booking, hours past pickup "
            "window end). Does NOT know any business rules itself -- retrieve the "
            "applicable rule via search_documents first, then use this tool to "
            "compute the concrete numbers. Use end='now' to mean the dataset's "
            "reference snapshot time, NOT real wall-clock time."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": ["minutes_between", "percentage_of", "min_of", "reference_time"],
                },
                "start": {"type": "string", "description": "ISO-ish timestamp, for minutes_between."},
                "end": {"type": "string", "description": "ISO-ish timestamp or 'now', for minutes_between."},
                "amount": {"type": "number", "description": "For percentage_of."},
                "percent": {"type": "number", "description": "For percentage_of."},
                "values": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "For min_of.",
                },
            },
            "required": ["operation"],
        },
    },
    {
        "name": "propose_action",
        "description": (
            "STEP 1 of any state-changing action (escalation, ticket update, "
            "follow-up task). Validates permissions and returns a human-readable "
            "preview plus a pending_action_id. This does NOT execute anything. "
            "You must show the preview to the user and get explicit confirmation "
            "before calling confirm_action. Not available to customer sessions -- "
            "customers should be told their request will be escalated to the "
            "support team instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action_type": {
                    "type": "string",
                    "enum": ["create_escalation", "update_ticket", "create_task"],
                },
                "payload": {
                    "type": "object",
                    "description": (
                        "Fields relevant to the action, e.g. for create_escalation: "
                        "{ticket_id or order_id, priority, reason, credit_amount_inr?}. "
                        "For update_ticket: {ticket_id, new_status, note}. "
                        "For create_task: {title, description, assigned_to, due_date, "
                        "related_account_id?, related_order_id?, related_ticket_id?}."
                    ),
                },
            },
            "required": ["action_type", "payload"],
        },
    },
    {
        "name": "confirm_action",
        "description": (
            "STEP 2 of a state-changing action. Only call this AFTER the user has "
            "explicitly confirmed (e.g. said 'yes', 'go ahead', 'confirm') in "
            "response to the preview from propose_action. Pass confirm=false if "
            "the user declines."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pending_action_id": {"type": "string"},
                "confirm": {"type": "boolean"},
            },
            "required": ["pending_action_id", "confirm"],
        },
    },
]


def to_openai_style_tools(tools: list[dict]) -> list[dict]:
    """
    Converts the Anthropic-format tool schemas above into the OpenAI-style
    function-calling format that Ollama (and OpenAI-compatible servers)
    expect: {"type": "function", "function": {"name", "description",
    "parameters"}}. Used only when running against a local Ollama model
    instead of the Anthropic API.
    """
    converted = []
    for t in tools:
        converted.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["input_schema"],
                },
            }
        )
    return converted
