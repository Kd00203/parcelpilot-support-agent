"""
Automated tests for the parts of the system that must never regress:
access control enforcement and the two-phase action confirmation flow.

Run with: PYTHONPATH=<repo>/backend pytest backend/tests -v
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from app.data.access_control import create_session
from app.agent.tool_dispatch import dispatch_tool as _dispatch_tool


@pytest.fixture
def northstar_customer():
    return create_session("t-cust", "customer", "ACCT-001", "Test Customer")


@pytest.fixture
def support_agent():
    return create_session("t-agent", "support_agent", None, "Rohit")


@pytest.fixture
def manager():
    return create_session("t-mgr", "manager", None, "Priya")


def test_customer_cannot_see_other_account_agreement(northstar_customer):
    result, is_error = _dispatch_tool(
        northstar_customer, "search_documents", {"query": "cancellation fee", "top_k": 10}
    )
    sources = {r["source_file"] for r in result}
    assert "06_LumenWorks_Service_Agreement.pdf" not in sources
    assert "05_Northstar_Logistics_Enterprise_Agreement.pdf" in sources


def test_customer_cannot_view_other_account_order(northstar_customer):
    result, is_error = _dispatch_tool(
        northstar_customer, "query_operational_data", {"entity_type": "order", "entity_id": "ORD-2001"}
    )
    assert is_error is True
    assert result.get("type") == "permission_denied"


def test_customer_can_view_own_order(northstar_customer):
    result, is_error = _dispatch_tool(
        northstar_customer, "query_operational_data", {"entity_type": "order", "entity_id": "ORD-1001"}
    )
    assert is_error is False
    assert result["order_id"] == "ORD-1001"


def test_customer_cannot_propose_actions(northstar_customer):
    result, is_error = _dispatch_tool(
        northstar_customer,
        "propose_action",
        {"action_type": "create_escalation", "payload": {"ticket_id": "TKT-501", "reason": "test"}},
    )
    assert is_error is True


def test_internal_sees_all_agreements(support_agent):
    result, is_error = _dispatch_tool(
        support_agent, "search_documents", {"query": "cancellation fee", "top_k": 10}
    )
    sources = {r["source_file"] for r in result}
    assert "05_Northstar_Logistics_Enterprise_Agreement.pdf" in sources
    assert "06_LumenWorks_Service_Agreement.pdf" in sources


def test_propose_then_confirm_action_flow(support_agent):
    proposed, is_error = _dispatch_tool(
        support_agent,
        "propose_action",
        {"action_type": "create_escalation", "payload": {"ticket_id": "TKT-501", "priority": "P1", "reason": "Outage breach"}},
    )
    assert is_error is False
    assert proposed["requires_confirmation"] is True
    pending_id = proposed["pending_action_id"]

    confirmed, is_error2 = _dispatch_tool(
        support_agent, "confirm_action", {"pending_action_id": pending_id, "confirm": True}
    )
    assert is_error2 is False
    assert confirmed["status"] == "executed"


def test_reject_action_does_not_execute(support_agent):
    proposed, _ = _dispatch_tool(
        support_agent,
        "propose_action",
        {"action_type": "create_task", "payload": {"title": "test task"}},
    )
    pending_id = proposed["pending_action_id"]
    rejected, is_error = _dispatch_tool(
        support_agent, "confirm_action", {"pending_action_id": pending_id, "confirm": False}
    )
    assert is_error is False
    assert rejected["status"] == "rejected"


def test_support_agent_blocked_from_large_credit(support_agent):
    result, is_error = _dispatch_tool(
        support_agent,
        "propose_action",
        {"action_type": "create_escalation", "payload": {"ticket_id": "TKT-502", "credit_amount_inr": 1500, "reason": "large credit"}},
    )
    assert is_error is True


def test_manager_can_propose_large_credit(manager):
    result, is_error = _dispatch_tool(
        manager,
        "propose_action",
        {"action_type": "create_escalation", "payload": {"ticket_id": "TKT-502", "credit_amount_inr": 1500, "reason": "large credit"}},
    )
    assert is_error is False
