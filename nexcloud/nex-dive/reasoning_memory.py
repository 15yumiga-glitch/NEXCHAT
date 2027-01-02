"""Persistent, privacy-bounded reasoning lessons for NEX DIVE.

Only explicit user feedback is stored. This is retrieval memory, not model-weight
fine-tuning. Lessons are local JSON, bounded in size, and treated as context.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

_LOCK = threading.RLock()
MAX_LESSONS = 300
MAX_TEXT = 1200


def _path() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NEXDIVE"
    return root / "reasoning_lessons.json"


def _terms(value: str) -> set[str]:
    return {part for part in re.findall(r"[a-zA-Z0-9가-힣]{2,}", value.lower())}


def _read() -> list[dict]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        return [x for x in data if isinstance(x, dict) and isinstance(x.get("lesson"), str)][-MAX_LESSONS:] if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _write(items: list[dict]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="nex-lessons-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(items[-MAX_LESSONS:], handle, ensure_ascii=False, indent=2)
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def add_lesson(task: str, lesson: str, outcome: str = "correction") -> dict:
    task = " ".join(task.split()) if isinstance(task, str) else ""
    lesson = " ".join(lesson.split()) if isinstance(lesson, str) else ""
    if not 2 <= len(task) <= 240 or not 4 <= len(lesson) <= MAX_TEXT:
        raise ValueError("TASK_OR_LESSON_INVALID")
    if outcome not in {"correction", "success", "failure", "preference"}:
        raise ValueError("OUTCOME_INVALID")
    item = {"task": task, "lesson": lesson, "outcome": outcome,
            "created_at": datetime.now(timezone.utc).isoformat()}
    with _LOCK:
        items = _read()
        key = (task.casefold(), lesson.casefold())
        items = [x for x in items if (str(x.get("task", "")).casefold(), str(x.get("lesson", "")).casefold()) != key]
        items.append(item)
        _write(items)
    return item


def relevant_lessons(query: str, limit: int = 5) -> list[dict]:
    if not isinstance(query, str) or not query.strip():
        return []
    terms = _terms(query)
    with _LOCK:
        items = _read()
    scored = []
    for item in items:
        combined = str(item.get("task", "")) + " " + str(item.get("lesson", ""))
        overlap = len(terms & _terms(combined))
        if overlap:
            scored.append((overlap, item))
    scored.sort(key=lambda pair: (pair[0], pair[1].get("created_at", "")), reverse=True)
    return [{"task": x["task"], "lesson": x["lesson"], "outcome": x["outcome"]}
            for _, x in scored[:max(0, min(limit, 10))]]


def list_lessons() -> list[dict]:
    with _LOCK:
        return _read()


def clear_lessons() -> int:
    with _LOCK:
        count = len(_read())
        _write([])
        return count
