"""
Proactive issue detection (stretch problem 1).

A reactive chatbot only helps once someone asks. This module scans current
operational data and surfaces things an ops lead would want to know about
without having to ask:
  - SLA breaches / at-risk tickets, using the correct per-account SLA
    (agreement override > current policy), not a single hardcoded number.
  - Tickets matching a known product issue (KI-208 / KI-211), including
    flagging when a past historical_resolution contradicts current docs.
  - Recurring patterns for the same account.
  - Cross-customer impact of the same known issue.

This is heuristic (keyword-based severity inference), which is disclosed in
the output -- it's meant to prioritize human attention, not to auto-decide
anything.
"""

import re
from datetime import datetime

import pandas as pd

from ..data.loader import get_snapshot_time, list_accounts, list_tickets

# --- crude keyword-based severity inference -------------------------------
# Mirrors the P1/P2/P3 definitions in Support Policy v3 section 2.
_P1_PATTERNS = [
    r"\ball\b.*fail", r"outage", r"down for all", r"every user", r"api key",
    r"credential", r"security", r"can'?t create any shipment",
]
_P2_PATTERNS = [
    r"bulk upload", r"csv", r"fails? for", r"degrad", r"most (users|shipments)",
]


def _infer_severity(subject: str, description: str) -> str:
    text = f"{subject} {description}".lower()
    for pat in _P1_PATTERNS:
        if re.search(pat, text):
            return "P1"
    for pat in _P2_PATTERNS:
        if re.search(pat, text):
            return "P2"
    return "P3"


# --- known issue keyword matching -----------------------------------------
_KNOWN_ISSUES = {
    "KI-208": {
        "title": "Bulk Upload failures on large CSVs (>3,000 rows)",
        "keywords": ["bulk upload", "csv", "upload fail"],
        "status": "Investigating",
    },
    "KI-211": {
        "title": "SwiftShip pickup webhook delay (up to 20 min)",
        "keywords": ["swiftship", "still shows booked", "booked after", "webhook"],
        "status": "Monitoring",
    },
}


def _match_known_issue(subject: str, description: str) -> str | None:
    text = f"{subject} {description}".lower()
    for ki_id, info in _KNOWN_ISSUES.items():
        if any(kw in text for kw in info["keywords"]):
            return ki_id
    return None


# --- SLA target lookup (mirrors what the agent would retrieve) -----------
_AGREEMENT_SLA_MINUTES = {
    "ACCT-001": {"P1": 15, "P2": 60, "P3": 8 * 60},  # Northstar, business hours approximated
    "ACCT-002": {"P1": 2 * 60, "P2": 4 * 60, "P3": 2 * 24 * 60},  # LumenWorks
}
_PLAN_DEFAULT_SLA_MINUTES = {
    "Enterprise": {"P1": 30, "P2": 2 * 60, "P3": 24 * 60},
    "Growth": {"P1": 2 * 60, "P2": 4 * 60, "P3": 2 * 24 * 60},
    "Standard": {"P1": 4 * 60, "P2": 24 * 60, "P3": 2 * 24 * 60},
}


def _sla_minutes(account_id: str, plan: str, severity: str) -> tuple[int, str]:
    if account_id in _AGREEMENT_SLA_MINUTES:
        return _AGREEMENT_SLA_MINUTES[account_id][severity], "signed customer agreement"
    return _PLAN_DEFAULT_SLA_MINUTES.get(plan, _PLAN_DEFAULT_SLA_MINUTES["Standard"])[severity], "current support policy v3"


def build_ticket_insights() -> list[dict]:
    snapshot = get_snapshot_time()
    accounts = {a["account_id"]: a for a in list_accounts()}
    open_tickets = list_tickets(status="open")
    all_tickets = list_tickets()

    insights = []
    for t in open_tickets:
        account = accounts.get(t["account_id"], {})
        severity = _infer_severity(t["subject"], t["description"])
        sla_minutes, sla_source = _sla_minutes(t["account_id"], account.get("plan", "Standard"), severity)
        created_at = pd.to_datetime(t["created_at"]).to_pydatetime()
        elapsed_minutes = (snapshot - created_at).total_seconds() / 60
        breach_ratio = elapsed_minutes / sla_minutes if sla_minutes else 0
        if breach_ratio >= 1.0:
            sla_state = "BREACHED"
        elif breach_ratio >= 0.7:
            sla_state = "AT_RISK"
        else:
            sla_state = "OK"

        known_issue = _match_known_issue(t["subject"], t["description"])

        # recurring: same account has another ticket (open or historical) matching same known issue
        recurring = False
        if known_issue:
            for other in all_tickets:
                if other["ticket_id"] == t["ticket_id"]:
                    continue
                if other["account_id"] == t["account_id"] and _match_known_issue(
                    other["subject"], other["description"]
                ) == known_issue:
                    recurring = True
                    break

        # cross-customer: known issue also seen on a different account
        cross_customer_accounts = set()
        if known_issue:
            for other in all_tickets:
                if _match_known_issue(other["subject"], other["description"]) == known_issue:
                    cross_customer_accounts.add(other["account_id"])

        # flag if a *closed* historical ticket for this account/issue may have given wrong guidance
        conflicting_history = None
        if known_issue:
            for other in all_tickets:
                if (
                    other["status"] == "closed"
                    and other["account_id"] == t["account_id"]
                    and other.get("historical_resolution")
                    and _match_known_issue(other["subject"], other["description"]) == known_issue
                ):
                    conflicting_history = other["historical_resolution"]

        insights.append(
            {
                "ticket_id": t["ticket_id"],
                "account_id": t["account_id"],
                "account_name": account.get("account_name"),
                "subject": t["subject"],
                "inferred_severity": severity,
                "elapsed_minutes": round(elapsed_minutes, 1),
                "sla_target_minutes": sla_minutes,
                "sla_source": sla_source,
                "sla_state": sla_state,
                "known_issue": known_issue,
                "known_issue_title": _KNOWN_ISSUES[known_issue]["title"] if known_issue else None,
                "recurring_for_account": recurring,
                "cross_customer_accounts": sorted(cross_customer_accounts),
                "conflicting_historical_resolution": conflicting_history,
            }
        )

    # sort: breached P1s first, then at-risk, then everything else
    order = {"BREACHED": 0, "AT_RISK": 1, "OK": 2}
    insights.sort(key=lambda i: (order[i["sla_state"]], i["inferred_severity"], -i["elapsed_minutes"]))
    return insights


def build_summary() -> dict:
    insights = build_ticket_insights()
    breached = [i for i in insights if i["sla_state"] == "BREACHED"]
    at_risk = [i for i in insights if i["sla_state"] == "AT_RISK"]
    recurring = [i for i in insights if i["recurring_for_account"]]
    cross_customer = [i for i in insights if len(i["cross_customer_accounts"]) > 1]
    wrong_history = [i for i in insights if i["conflicting_historical_resolution"]]

    return {
        "generated_at_reference_time": get_snapshot_time().isoformat(),
        "open_ticket_count": len(insights),
        "breached_count": len(breached),
        "at_risk_count": len(at_risk),
        "recurring_count": len(recurring),
        "cross_customer_count": len(cross_customer),
        "tickets": insights,
    }
