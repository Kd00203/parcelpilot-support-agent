"""
Agent orchestrator entry point. Routes to one of two backends based on the
LLM_PROVIDER env var:

  - "anthropic" (default): Claude via the Anthropic API. Requires
    ANTHROPIC_API_KEY and a funded account.
  - "ollama": a free local model via Ollama. Requires Ollama running
    locally with a tool-calling-capable model pulled. See
    agent/ollama_backend.py for setup notes. Tool-use reliability is
    meaningfully weaker than Claude -- this exists as a $0 fallback for
    development/demo purposes, not as a recommended production backend.

Both backends share the same access-control-enforcing tool dispatch
(agent/tool_dispatch.py), so permission behavior is identical regardless of
which model is answering -- only the "talk to the model" plumbing differs.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Any

import anthropic

from ..data.access_control import Session
from .system_prompts import system_prompt_for
from .tool_dispatch import ToolStep, dispatch_tool, tools_for_session

PROVIDER = os.environ.get("LLM_PROVIDER", "anthropic").lower()
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file (see .env.example), "
                "or set LLM_PROVIDER=ollama in .env to use a free local model instead."
            )
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


@dataclass
class TurnResult:
    reply: str
    steps: list[ToolStep] = field(default_factory=list)
    messages: list = field(default_factory=list)  # full updated history, incl. tool blocks


def run_turn(session: Session, history: list[dict], user_message: str) -> TurnResult:
    """
    history: prior-turn messages in this session's provider-specific format
    (Anthropic content-block format, or OpenAI/Ollama role+content format --
    NOT interchangeable between providers). Appends user_message, runs the
    tool loop, and returns the final reply + tool trace for THIS turn.
    """
    if PROVIDER == "ollama":
        from .ollama_backend import run_turn_ollama  # lazy import: only needed if selected

        result = run_turn_ollama(session, history, user_message)
        return TurnResult(reply=result.reply, steps=result.steps, messages=result.messages)

    return _run_turn_anthropic(session, history, user_message)


def _run_turn_anthropic(session: Session, history: list[dict], user_message: str) -> TurnResult:
    client = _get_client()
    messages = list(history) + [{"role": "user", "content": user_message}]
    steps: list[ToolStep] = []
    tools = tools_for_session(session)
    system = system_prompt_for(session.role) + f"\n\nCurrent session: role={session.role}, " + (
        f"account_id={session.account_id}, user={session.user_name}."
        if session.role == "customer"
        else f"user={session.user_name}."
    )

    for _ in range(8):  # hard cap on tool round-trips per turn
        response = client.messages.create(
            model=MODEL,
            max_tokens=1500,
            system=system,
            tools=tools,
            messages=messages,
        )

        if response.stop_reason != "tool_use":
            final_text = "".join(
                block.text for block in response.content if block.type == "text"
            )
            messages.append({"role": "assistant", "content": response.content})
            return TurnResult(reply=final_text, steps=steps, messages=messages)

        # Model wants to use one or more tools.
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            result, is_error = dispatch_tool(session, block.name, block.input)
            steps.append(ToolStep(tool_name=block.name, tool_input=block.input, tool_output=result, is_error=is_error))
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, default=str),
                    "is_error": is_error,
                }
            )
        messages.append({"role": "user", "content": tool_results})

    return TurnResult(
        reply="I wasn't able to finish reasoning about this within the tool-call limit. "
        "Could you rephrase or narrow the question?",
        steps=steps,
        messages=messages,
    )
