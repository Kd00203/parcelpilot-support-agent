"""
Tool dispatch shared by every LLM backend (Anthropic API, local Ollama).

Keeping this in one place means access control and business logic are
enforced identically no matter which model is answering -- only the
"talk to the model" plumbing differs per backend.
"""

from dataclasses import dataclass
from typing import Any

from ..data import calculations
from ..data import actions as actions_mod
from ..data import loader
from ..data.access_control import PermissionError_, Session
from ..data.retrieval import search_documents
from .tools_schema import TOOLS


@dataclass
class ToolStep:
    tool_name: str
    tool_input: dict
    tool_output: Any
    is_error: bool = False


def tools_for_session(session: Session) -> list[dict]:
    if session.role == "customer":
        # Customers never get direct access to propose_action/confirm_action.
        return [t for t in TOOLS if t["name"] not in ("propose_action", "confirm_action")]
    return TOOLS


def dispatch_tool(session: Session, name: str, tool_input: dict) -> tuple[Any, bool]:
    """Returns (result, is_error)."""
    try:
        if name == "search_documents":
            result = search_documents(
                query=tool_input["query"],
                account_id=session.scoped_account_id(),
                top_k=tool_input.get("top_k", 5),
            )
            return result, False

        if name == "query_operational_data":
            return _query_operational_data(session, tool_input), False

        if name == "calculate":
            return _calculate(tool_input), False

        if name == "propose_action":
            result = actions_mod.propose_action(
                session, tool_input["action_type"], tool_input.get("payload", {})
            )
            return result, False

        if name == "confirm_action":
            result = actions_mod.confirm_action(
                session, tool_input["pending_action_id"], tool_input["confirm"]
            )
            return result, False

        return {"error": f"Unknown tool: {name}"}, True

    except PermissionError_ as e:
        return {"error": str(e), "type": "permission_denied"}, True
    except Exception as e:  # noqa: BLE001 - surfaced to the model as a tool error
        return {"error": str(e), "type": "tool_execution_error"}, True


def _query_operational_data(session: Session, tool_input: dict) -> Any:
    entity_type = tool_input["entity_type"]
    entity_id = tool_input.get("entity_id")
    scoped_account = session.scoped_account_id()

    if entity_type == "account":
        if not entity_id:
            return {"error": "entity_id (account_id) required"}
        if scoped_account and entity_id != scoped_account:
            raise PermissionError_(f"Not authorized to view account {entity_id}.")
        record = loader.get_account(entity_id)
        return record or {"error": f"Account {entity_id} not found"}

    if entity_type == "order":
        if not entity_id:
            return {"error": "entity_id (order_id) required"}
        record = loader.get_order(entity_id)
        if record is None:
            return {"error": f"Order {entity_id} not found"}
        if scoped_account and record["account_id"] != scoped_account:
            raise PermissionError_(f"Order {entity_id} does not belong to your account.")
        return record

    if entity_type == "ticket":
        if not entity_id:
            return {"error": "entity_id (ticket_id) required"}
        record = loader.get_ticket(entity_id)
        if record is None:
            return {"error": f"Ticket {entity_id} not found"}
        if scoped_account and record["account_id"] != scoped_account:
            raise PermissionError_(f"Ticket {entity_id} does not belong to your account.")
        return record

    if entity_type == "orders_for_account":
        target = entity_id or scoped_account
        if not target:
            return {"error": "entity_id (account_id) required"}
        if scoped_account and target != scoped_account:
            raise PermissionError_(f"Not authorized to view orders for {target}.")
        return loader.list_orders(account_id=target)

    if entity_type == "tickets_for_account":
        target = entity_id or scoped_account
        if not target:
            return {"error": "entity_id (account_id) required"}
        if scoped_account and target != scoped_account:
            raise PermissionError_(f"Not authorized to view tickets for {target}.")
        return loader.list_tickets(account_id=target, status=tool_input.get("status_filter"))

    return {"error": f"Unknown entity_type: {entity_type}"}


def _calculate(tool_input: dict) -> Any:
    op = tool_input["operation"]
    if op == "minutes_between":
        return calculations.minutes_between(tool_input["start"], tool_input["end"])
    if op == "percentage_of":
        return calculations.percentage_of(tool_input["amount"], tool_input["percent"])
    if op == "min_of":
        return calculations.min_of(*tool_input.get("values", []))
    if op == "reference_time":
        return calculations.get_reference_time()
    return {"error": f"Unknown operation: {op}"}
