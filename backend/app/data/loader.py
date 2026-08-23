"""
Loads ParcelPilot's structured operational data (accounts, orders, tickets)
from the supplied xlsx workbook at runtime.

Deliberately does NOT hardcode any record. The assessment states other
records/questions from the same source pack may be used, so every lookup
here reads live from the workbook.
"""

import os
from datetime import datetime
from functools import lru_cache

import pandas as pd

DATA_PACK_DIR = os.environ.get(
    "PARCELPILOT_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "data_pack"),
)
WORKBOOK_PATH = os.path.join(DATA_PACK_DIR, "ParcelPilot_Assessment_Data.xlsx")


def _parse_dt(value):
    if value is None or value == "" or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, datetime):
        return value
    return pd.to_datetime(value).to_pydatetime()


@lru_cache(maxsize=1)
def _load_workbook():
    xls = pd.ExcelFile(WORKBOOK_PATH)
    readme = pd.read_excel(xls, "README", header=None)
    accounts = pd.read_excel(xls, "accounts")
    orders = pd.read_excel(xls, "orders")
    tickets = pd.read_excel(xls, "tickets")

    snapshot_row = readme[readme[0] == "Dataset snapshot"]
    snapshot_str = snapshot_row.iloc[0, 1] if not snapshot_row.empty else None
    snapshot_time = pd.to_datetime(snapshot_str.split(" Asia/Kolkata")[0]) if snapshot_str else None

    return {
        "accounts": accounts,
        "orders": orders,
        "tickets": tickets,
        "snapshot_time": snapshot_time,
    }


def reload_workbook():
    """Clears the cache -- useful if the underlying file changes."""
    _load_workbook.cache_clear()


def get_snapshot_time() -> datetime:
    return _load_workbook()["snapshot_time"]


def get_account(account_id: str) -> dict | None:
    df = _load_workbook()["accounts"]
    row = df[df["account_id"] == account_id]
    if row.empty:
        return None
    return _clean_record(row.iloc[0].to_dict())


def list_accounts() -> list[dict]:
    df = _load_workbook()["accounts"]
    return [_clean_record(r) for r in df.to_dict(orient="records")]


def get_order(order_id: str) -> dict | None:
    df = _load_workbook()["orders"]
    row = df[df["order_id"] == order_id]
    if row.empty:
        return None
    return _clean_record(row.iloc[0].to_dict())


def list_orders(account_id: str | None = None) -> list[dict]:
    df = _load_workbook()["orders"]
    if account_id:
        df = df[df["account_id"] == account_id]
    return [_clean_record(r) for r in df.to_dict(orient="records")]


def get_ticket(ticket_id: str) -> dict | None:
    df = _load_workbook()["tickets"]
    row = df[df["ticket_id"] == ticket_id]
    if row.empty:
        return None
    return _clean_record(row.iloc[0].to_dict())


def list_tickets(account_id: str | None = None, status: str | None = None) -> list[dict]:
    df = _load_workbook()["tickets"]
    if account_id:
        df = df[df["account_id"] == account_id]
    if status:
        df = df[df["status"] == status]
    return [_clean_record(r) for r in df.to_dict(orient="records")]


def _clean_record(record: dict) -> dict:
    """Converts NaT/NaN to None and Timestamps to ISO strings for JSON/tool output."""
    out = {}
    for k, v in record.items():
        if v is None:
            out[k] = None
        elif isinstance(v, float) and pd.isna(v):
            out[k] = None
        elif isinstance(v, pd.Timestamp):
            out[k] = None if pd.isna(v) else v.isoformat()
        else:
            out[k] = v
    return out
