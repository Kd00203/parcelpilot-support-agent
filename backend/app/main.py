import os
import uuid
from typing import Literal, Optional

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agent.orchestrator import run_turn
from .data.access_control import create_session, get_session
from .data.loader import list_accounts
from .insights.proactive import build_summary

app = FastAPI(title="ParcelPilot AI Support")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# session_id -> list of Anthropic-format messages (chat history for that session)
_HISTORY: dict[str, list] = {}


class LoginRequest(BaseModel):
    role: Literal["customer", "support_agent", "manager"]
    account_id: Optional[str] = None
    user_name: str = "Guest"


class LoginResponse(BaseModel):
    session_id: str
    role: str
    account_id: Optional[str]
    user_name: str


@app.get("/api/accounts")
def api_accounts():
    """So the demo UI can offer a realistic account picker for the customer login."""
    return [{"account_id": a["account_id"], "account_name": a["account_name"]} for a in list_accounts()]


@app.post("/api/login", response_model=LoginResponse)
def api_login(req: LoginRequest):
    if req.role == "customer" and not req.account_id:
        raise HTTPException(400, "account_id is required for customer role.")
    session_id = str(uuid.uuid4())
    session = create_session(
        session_id=session_id,
        role=req.role,
        account_id=req.account_id if req.role == "customer" else None,
        user_name=req.user_name,
    )
    _HISTORY[session_id] = []
    return LoginResponse(
        session_id=session.session_id,
        role=session.role,
        account_id=session.account_id,
        user_name=session.user_name,
    )


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ToolStepOut(BaseModel):
    tool_name: str
    tool_input: dict
    tool_output: object
    is_error: bool


class ChatResponse(BaseModel):
    reply: str
    steps: list[ToolStepOut]


@app.post("/api/chat", response_model=ChatResponse)
def api_chat(req: ChatRequest):
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(404, "Session not found. Please log in again.")

    history = _HISTORY.get(req.session_id, [])
    result = run_turn(session, history, req.message)

    # Persist the FULL message trace (including intermediate tool_use /
    # tool_result blocks), not just the final reply text, so multi-turn flows
    # like "propose_action now, confirm_action next turn" keep the
    # pending_action_id and tool context available to the model.
    _HISTORY[req.session_id] = result.messages

    return ChatResponse(
        reply=result.reply,
        steps=[
            ToolStepOut(
                tool_name=s.tool_name, tool_input=s.tool_input, tool_output=s.tool_output, is_error=s.is_error
            )
            for s in result.steps
        ],
    )


@app.get("/api/insights")
def api_insights():
    return build_summary()


# Serve the built frontend (static files) if present.
_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(_FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
