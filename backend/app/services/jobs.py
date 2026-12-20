"""Durable in-process/JSON-backed background job registry for Heatwise."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "jobs.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> dict[str, dict[str, Any]]:
    if not _STORE_PATH.exists():
        return {}
    try:
        return json.loads(_STORE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("Cannot read job history") from exc


def _save(data: dict[str, dict[str, Any]]) -> None:
    _STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = _STORE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(_STORE_PATH)


def create_job(kind: str, inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    now = _now()
    record = {
        "id": job_id,
        "kind": kind,
        "status": "queued",
        "progress": 0,
        "inputs": inputs or {},
        "outputs": None,
        "error": None,
        "retries": 0,
        "created_at": now,
        "updated_at": now,
    }
    with _LOCK:
        data = _load()
        key = record["inputs"].get("request_id")
        if kind == "city_report" and key:
            for previous in data.values():
                if previous["kind"] == kind and previous["inputs"] == record["inputs"] and previous["status"] != "failed":
                    return {**previous, "reused": True}
        data[job_id] = record
        _save(data)
    return record


def update_job(job_id: str, **updates: Any) -> dict[str, Any] | None:
    with _LOCK:
        data = _load()
        rec = data.get(job_id)
        if not rec:
            return None
        rec.update(updates)
        rec["updated_at"] = _now()
        data[job_id] = rec
        _save(data)
        return rec


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        return _load().get(job_id)


def list_jobs(limit: int = 50, city: str | None = None) -> list[dict[str, Any]]:
    with _LOCK:
        items = list(_load().values())
    if city:
        items = [i for i in items if str((i.get("inputs") or {}).get("city")).strip().casefold() == city.strip().casefold()]
    items.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return items[:limit]
