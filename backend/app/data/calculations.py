"""
Calculation tool.

Deliberately generic: it computes time deltas and simple numeric operations,
but does NOT bake in business rules like "cancellation fee = 250" or
"credit threshold = 2 hours". Those rules live in the documents (and may be
overridden per-account), so the agent must retrieve the applicable rule via
search_documents and then use this tool to compute the concrete numbers
(minutes elapsed, hours past window, percentage of a fee) needed to apply it.
This keeps a contract override from ever being contradicted by hardcoded code.
"""

from datetime import datetime

import pandas as pd

from .loader import get_snapshot_time


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return pd.to_datetime(ts).to_pydatetime()


def minutes_between(start: str, end: str) -> dict:
    """Minutes elapsed from start to end (ISO-like strings). end may be
    'now' to use the dataset reference snapshot time."""
    start_dt = _parse(start)
    end_dt = get_snapshot_time() if end == "now" else _parse(end)
    if start_dt is None or end_dt is None:
        return {"error": "could not parse start/end timestamps", "start": start, "end": end}
    delta = end_dt - start_dt
    minutes = delta.total_seconds() / 60
    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "minutes": round(minutes, 1),
        "hours": round(minutes / 60, 2),
    }


def percentage_of(amount: float, percent: float) -> dict:
    return {"amount": amount, "percent": percent, "result": round(amount * percent / 100, 2)}


def min_of(*values: float) -> dict:
    vals = [v for v in values if v is not None]
    return {"values": vals, "min": min(vals) if vals else None}


def get_reference_time() -> dict:
    """The dataset's fixed 'now' for all time-based reasoning, per the
    workbook README. The agent should use this instead of assuming real
    wall-clock time."""
    t = get_snapshot_time()
    return {"reference_time": t.isoformat(), "timezone": "Asia/Kolkata"}
