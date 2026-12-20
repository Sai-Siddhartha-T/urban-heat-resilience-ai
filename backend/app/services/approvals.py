"""Durable Human-in-the-Loop (HITL) approval checkpoint store for Heatwise workflows."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "approvals.json"
VALID_DECISIONS = {"approved", "changes_requested", "rejected"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> dict[str, dict[str, Any]]:
    if not _STORE_PATH.exists():
        return {}
    try:
        return json.loads(_STORE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict[str, dict[str, Any]]) -> None:
    _STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    _STORE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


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
