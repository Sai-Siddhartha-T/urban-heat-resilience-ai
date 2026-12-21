"""Durable Human-in-the-Loop (HITL) approval checkpoint store for Heatwise workflows."""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "approvals.json"
VALID_DECISIONS = {"approved", "changes_requested", "rejected"}


class DecisionConflict(Exception):
    """Another reviewer has already decided this request."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> dict[str, dict[str, Any]]:
    if not _STORE_PATH.exists():
        return {}
    try:
        records = json.loads(_STORE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("Cannot read saved reviews") from exc
    if not isinstance(records, dict) or any(
        not isinstance(item, dict) or item.get("id") != key or
        item.get("status") not in VALID_DECISIONS | {"pending"}
        for key, item in records.items()
    ):
        raise RuntimeError("Invalid saved reviews")
    return records


def _save(data: dict[str, dict[str, Any]]) -> None:
    _STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = _STORE_PATH.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(_STORE_PATH)
    finally:
        temp.unlink(missing_ok=True)


def create_approval(
    city: str,
    workflow_id: str,
    summary: str,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    approval_id = str(uuid.uuid4())
    record = {
        "id": approval_id,
        "workflow_id": workflow_id,
        "city": city,
        "status": "pending",
        "summary": summary,
        "evidence": evidence or {},
        "reviewer": None,
        "decision_note": None,
        "created_at": _now(),
        "decided_at": None,
    }
    with _LOCK:
        data = _load()
        data[approval_id] = record
        _save(data)
    return record


def decide_approval(
    approval_id: str,
    decision: str,
    reviewer: str,
    decision_note: str | None = None,
) -> dict[str, Any] | None:
    if decision not in VALID_DECISIONS:
        raise ValueError(f"Invalid decision '{decision}'. Expected one of {sorted(VALID_DECISIONS)}.")
    with _LOCK:
        data = _load()
        rec = data.get(approval_id)
        if not rec:
            return None
        if rec["status"] != "pending":
            if rec["status"] == decision:
                return rec
            raise DecisionConflict("This request has already been reviewed.")
        rec["status"] = decision
        rec["reviewer"] = reviewer
        rec["decision_note"] = decision_note
        rec["decided_at"] = _now()
        data[approval_id] = rec
        _save(data)
        return rec


def list_approvals(status: str | None = None, limit: int = 50, city: str | None = None) -> list[dict[str, Any]]:
    with _LOCK:
        items = list(_load().values())
    if status:
        items = [i for i in items if i.get("status") == status]
    if city:
        items = [i for i in items if str(i.get("city")).strip().casefold() == city.strip().casefold()]
    items.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return items[:limit]
