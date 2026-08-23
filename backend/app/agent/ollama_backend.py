"""
Local Ollama backend -- a free, no-API-key alternative to the Anthropic
backend, for anyone who can't fund an Anthropic API key for this project.

Requires Ollama (https://ollama.com) running locally with a tool-calling-
capable model pulled, e.g.:

    ollama pull llama3.1        # or qwen2.5, mistral-nemo, firefunction-v2

Set in .env:
    LLM_PROVIDER=ollama
    OLLAMA_MODEL=llama3.1
    OLLAMA_HOST=http://localhost:11434   (default, usually no need to set)

Tool-use reliability with local models is meaningfully weaker than Claude --
expect more missed tool calls, more argument-format mistakes, and shorter
effective context. This is a demo/dev fallback, not a recommended
production backend.
"""

import json
import os

import ollama

from ..data.access_control import Session
from .system_prompts import system_prompt_for
from .tool_dispatch import ToolStep, dispatch_tool, tools_for_session
from .tools_schema import to_openai_style_tools

OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

_client = None


def _get_client() -> ollama.Client:
    global _client
    if _client is None:
        _client = ollama.Client(host=OLLAMA_HOST)
    return _client


class TurnResult:
    def __init__(self, reply: str, steps: list[ToolStep], messages: list):
        self.reply = reply
        self.steps = steps
        self.messages = messages


def run_turn_ollama(session: Session, history: list[dict], user_message: str) -> TurnResult:
    """
    Same contract as the Anthropic run_turn(): appends user_message to
    history, runs the tool loop against a local Ollama model, and returns
    the final reply + tool trace. Message format here is OpenAI/Ollama-style
    (role + content, tool_calls, role="tool" results) rather than Anthropic's
    content-block format -- the two backends' history formats are not
    interchangeable, so a session should stick to one provider for its
    lifetime.
    """
    client = _get_client()
    system = system_prompt_for(session.role) + f"\n\nCurrent session: role={session.role}, " + (
        f"account_id={session.account_id}, user={session.user_name}."
        if session.role == "customer"
        else f"user={session.user_name}."
    )

    messages = [{"role": "system", "content": system}] + list(history) + [
        {"role": "user", "content": user_message}
    ]
    steps: list[ToolStep] = []
    tools = to_openai_style_tools(tools_for_session(session))

    for _ in range(8):  # hard cap on tool round-trips per turn
        response = client.chat(
            model=OLLAMA_MODEL,
            messages=messages,
            tools=tools,
        )
        msg = response["message"]
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            reply_text = msg.get("content", "")
            messages.append({"role": "assistant", "content": reply_text})
            return TurnResult(reply=reply_text, steps=steps, messages=messages)

        messages.append(
            {
                "role": "assistant",
                "content": msg.get("content", ""),
                "tool_calls": tool_calls,
            }
        )

        for call in tool_calls:
            fn = call["function"]
            name = fn["name"]
            args = fn.get("arguments", {})
            if isinstance(args, str):  # some models emit a JSON string
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}

            result, is_error = dispatch_tool(session, name, args)
            steps.append(ToolStep(tool_name=name, tool_input=args, tool_output=result, is_error=is_error))
            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps(result, default=str),
                }
            )

    return TurnResult(
        reply="I wasn't able to finish reasoning about this within the tool-call limit. "
        "Could you rephrase or narrow the question?",
        steps=steps,
        messages=messages,
    )
