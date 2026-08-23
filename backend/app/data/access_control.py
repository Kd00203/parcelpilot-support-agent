"""
Session/role model + access-control enforcement.

Critically, these checks live in the *tool/data layer*, not in the system
prompt. Even if the agent's reasoning goes wrong or a prompt-injection
attempt appears in retrieved content, a customer session physically cannot
fetch another account's orders/tickets/agreement, and a support_agent role
cannot execute actions reserved for managers.
"""

from dataclasses import dataclass
from typing import Literal, Optional

Role = Literal["customer", "support_agent", "manager"]


class PermissionError_(Exception):
    """Raised (and caught by the tool layer, turned into a tool error result
    the model sees) when a session tries to access data/actions it is not
    scoped for."""


@dataclass
class Session:
    session_id: str
    role: Role
    account_id: Optional[str] = None  # required + fixed for role="customer"
    user_name: str = "Unknown"

    @property
    def is_internal(self) -> bool:
        return self.role in ("support_agent", "manager")

    def scoped_account_id(self) -> Optional[str]:
        """None means 'no restriction' (internal roles); a customer session
        is always pinned to exactly one account."""
        return self.account_id if self.role == "customer" else None

    def assert_can_view_account(self, account_id: str):
        if self.role == "customer" and account_id != self.account_id:
            raise PermissionError_(
                f"Session {self.session_id} (customer, account={self.account_id}) "
                f"is not authorized to view account {account_id}."
            )

    def assert_can_execute_action(self, action_type: str, amount_inr: float | None = None):
        if self.role == "customer":
            raise PermissionError_(
                "Customer sessions cannot execute internal actions (escalations, "
                "ticket updates, tasks). Ask the support team instead."
            )
        if action_type == "issue_service_credit" and amount_inr and amount_inr > 1000:
            if self.role != "manager":
                raise PermissionError_(
                    f"Service credits above INR 1,000 require manager approval "
                    f"(current role: {self.role}). Escalate for manager sign-off "
                    f"instead of executing directly."
                )


# In-memory session registry for this mock app (real auth would replace this).
_SESSIONS: dict[str, Session] = {}


def create_session(session_id: str, role: Role, account_id: Optional[str], user_name: str) -> Session:
    if role == "customer" and not account_id:
        raise ValueError("Customer sessions must have an account_id.")
    s = Session(session_id=session_id, role=role, account_id=account_id, user_name=user_name)
    _SESSIONS[session_id] = s
    return s


def get_session(session_id: str) -> Optional[Session]:
    return _SESSIONS.get(session_id)
