"""Small local memory for opt-in screen descriptions; screenshots are never stored."""
from __future__ import annotations
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

_LOCK = threading.Lock()
MAX_ITEMS = 100

def memory_path() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) / "NEXDIVE" if base else Path.home() / ".nex_dive"
    return root / "observations.json"

def record_observation(description: str) -> dict:
    if not isinstance(description, str) or not description.strip():
        raise ValueError("관찰 메모가 비어 있어.")
    item = {"observed_at": datetime.now(timezone.utc).isoformat(), "description": description.strip()[:2000]}
    path = memory_path()
    with _LOCK:
        try:
            current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
            if not isinstance(current, list):
                current = []
        except (OSError, json.JSONDecodeError):
            current = []
        if current and isinstance(current[-1], dict) and current[-1].get("description") == item["description"]:
            current[-1]["observed_at"] = item["observed_at"]
            item = current[-1]
        else:
            current.append(item)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(current[-MAX_ITEMS:], ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)
    return item

def recent_observations(limit: int = 5) -> list[dict]:
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer")
    path = memory_path()
    with _LOCK:
        try:
            current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        except (OSError, json.JSONDecodeError):
            return []
    if not isinstance(current, list):
        return []
    return [item for item in current[-max(0, min(limit, MAX_ITEMS)):] if isinstance(item, dict)]
