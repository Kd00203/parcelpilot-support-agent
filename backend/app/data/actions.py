"""
State-changing action tool, mocked locally with a JSON file as the "DB".

Two-phase confirmation pattern:
  1. propose_action(...)  -> validates + stores a PENDING action, returns a
     human-readable preview and a pending_action_id. Nothing is persisted as
     "done" yet.
  2. confirm_action(pending_action_id, confirm=True/False) -> only on
     confirm=True does the action actually get executed/persisted. This is
     enforced here, not by trusting the model to "ask nicely" -- the action
     literally cannot execute without a matching confirmed record.

Supports three action types (assessment only requires one, we cover a few
for a fuller demo):
  - create_escalation
  - update_ticket   (status change / internal note; overlays on read-only xlsx)
  - create_task     (follow-up task for internal staff)
"""

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Literal, Optional

from .access_control import PermissionError_, Session
from .loader import get_snapshot_time, get_ticket

STORE_PATH = os.environ.get(
    "PARCELPILOT_ACTIONS_STORE",
    os.path.join(os.path.dirname(__file__), "..", "..", "actions_store.json"),
)

ActionType = Literal["create_escalation", "update_ticket", "create_task"]


@dataclass
class PendingAction:
    pending_action_id: str
    action_type: ActionType
    payload: dict
    proposed_by: str
    created_at: str
    status: str = "pending"  # pending | confirmed | rejected | executed


def _load_store() -> dict:
    if not os.path.exists(STORE_PATH):
        return {"pending": {}, "executed": []}
    with open(STORE_PATH, "r") as f:
        return json.load(f)


def _save_store(store: dict):
    with open(STORE_PATH, "w") as f:
        json.dump(store, f, indent=2, default=str)


def propose_action(session: Session, action_type: ActionType, payload: dict) -> dict:
    """Step 1: validate permissions + build a human-readable preview. Does
    NOT execute anything yet."""
    amount = payload.get("credit_amount_inr")
    session.assert_can_execute_action(
        "issue_service_credit" if action_type == "create_escalation" and payload.get("credit_amount_inr") else action_type,
        amount_inr=amount,
    )

    if action_type == "update_ticket":
        ticket = get_ticket(payload.get("ticket_id", ""))
        if ticket is None:
            raise ValueError(f"Ticket {payload.get('ticket_id')} not found.")

    pending_id = f"PA-{uuid.uuid4().hex[:8]}"
    store = _load_store()
    record = PendingAction(
        pending_action_id=pending_id,
        action_type=action_type,
        payload=payload,
        proposed_by=session.user_name,
        created_at=get_snapshot_time().isoformat(),
    )
    store["pending"][pending_id] = asdict(record)
    _save_store(store)

    return {
        "pending_action_id": pending_id,
        "action_type": action_type,
        "preview": _preview_text(action_type, payload),
        "requires_confirmation": True,
        "message": (
            "This action has NOT been executed. Show this preview to the user "
            "and call confirm_action with this pending_action_id and confirm=true "
            "only after the user explicitly confirms."
        ),
    }


def confirm_action(session: Session, pending_action_id: str, confirm: bool) -> dict:
    store = _load_store()
    record = store["pending"].get(pending_action_id)
    if record is None:
        return {"error": f"No pending action found with id {pending_action_id}."}
    if record["status"] != "pending":
        return {"error": f"Action {pending_action_id} already {record['status']}."}

    if not confirm:
        record["status"] = "rejected"
        _save_store(store)
        return {"pending_action_id": pending_action_id, "status": "rejected"}

    # Re-check permissions at confirm time too (session could differ).
    amount = record["payload"].get("credit_amount_inr")
    session.assert_can_execute_action(
        "issue_service_credit" if record["action_type"] == "create_escalation" and amount else record["action_type"],
        amount_inr=amount,
    )

    record["status"] = "executed"
    record["executed_at"] = get_snapshot_time().isoformat()
    store["executed"].append(record)
    _save_store(store)

    return {
        "pending_action_id": pending_action_id,
        "status": "executed",
        "result": _preview_text(record["action_type"], record["payload"], executed=True),
    }


def list_executed_actions() -> list[dict]:
    return _load_store().get("executed", [])


def _preview_text(action_type: ActionType, payload: dict, executed: bool = False) -> str:
    verb = "Created" if executed else "Would create"
    if action_type == "create_escalation":
        return (
            f"{verb} escalation for {payload.get('ticket_id') or payload.get('order_id')}: "
            f"priority={payload.get('priority', 'normal')}, reason=\"{payload.get('reason', '')}\""
        )
    if action_type == "update_ticket":
        return (
            f"{verb} update on {payload.get('ticket_id')}: "
            f"new_status={payload.get('new_status', '(unchanged)')}, "
            f"note=\"{payload.get('note', '')}\""
        )
    if action_type == "create_task":
        return (
            f"{verb} follow-up task \"{payload.get('title', '')}\" "
            f"assigned_to={payload.get('assigned_to', 'unassigned')}, "
            f"due={payload.get('due_date', 'unspecified')}"
        )
    return f"{verb} action {action_type} with payload {payload}"
