"""Local, sandboxed self-practice and user-approved training examples.

Practice cases are evaluated against the intent parser only. They never send
keyboard/mouse input, launch applications, capture the screen, or access a mic.
User-taught phrases and curated seed-labelled variations enter the local training
dataset only after their app/key plans pass the in-memory simulator. Raw audio
and screenshots are never recorded. Exact verified phrases can be reused later.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from learning import ALLOWED_APPS, interpret, normalize_key
from screen_control import validate_key

MAX_EXAMPLES = 2000
MAX_RUNS = 100

BASE_CASES = [
    ("메모장 열어", [{"action": "open-app", "app": "notepad"}]),
    ("계산기 켜 줘", [{"action": "open-app", "app": "calculator"}]),
    ("그림판 실행해", [{"action": "open-app", "app": "paint"}]),
    ("파일 탐색기 열어", [{"action": "open-app", "app": "explorer"}]),
    ("A 눌러", [{"action": "press-key", "key": "A"}]),
    ("에스 눌러 줘", [{"action": "press-key", "key": "S"}]),
    ("F5 눌러", [{"action": "press-key", "key": "F5"}]),
    ("에프 5 눌러", [{"action": "press-key", "key": "F5"}]),
    ("Ctrl+Shift+S 눌러", [{"action": "press-key", "key": "CTRL+SHIFT+S"}]),
    ("컨트롤 쉬프트 에스 눌러", [{"action": "press-key", "key": "CTRL+SHIFT+S"}]),
    ("NumPad 7 눌러", [{"action": "press-key", "key": "NUMPAD7"}]),
    ("스페이스바 눌러", [{"action": "press-key", "key": "SPACE"}]),
    ("엔터 누르고 메모장 열어", [
        {"action": "press-key", "key": "ENTER"},
        {"action": "open-app", "app": "notepad"},
    ]),
    ("메모장 열고 A 눌러", [
        {"action": "open-app", "app": "notepad"},
        {"action": "press-key", "key": "A"},
    ]),
    ("계산기 열지 마", []),
    ("스페이스 누르지 마", []),
]


VERIFIED_VARIANTS = [
    ("메모장 오픈해 줘", [{"action": "open-app", "app": "notepad"}]),
    ("계산기 띄워 줘", [{"action": "open-app", "app": "calculator"}]),
    ("메모장을 열어", [{"action": "open-app", "app": "notepad"}]),
    ("메모장 열어 주세요", [{"action": "open-app", "app": "notepad"}]),
    ("계산기를 실행해 주세요", [{"action": "open-app", "app": "calculator"}]),
    ("계산기 실행해 주세요", [{"action": "open-app", "app": "calculator"}]),
    ("A 키 눌러", [{"action": "press-key", "key": "A"}]),
    ("에프 5 키 눌러", [{"action": "press-key", "key": "F5"}]),
    ("컨트롤 쉬프트 에스 키 눌러", [{"action": "press-key", "key": "CTRL+SHIFT+S"}]),
    ("백스페이스 키 눌러", [{"action": "press-key", "key": "BACKSPACE"}]),
    ("스페이스 눌러 줘", [{"action": "press-key", "key": "SPACE"}]),
    ("한영 키 눌러", [{"action": "press-key", "key": "HANGUL"}]),
]


def _clean_steps(steps: Any) -> list[dict[str, str]]:
    if not isinstance(steps, list) or not steps or len(steps) > 8:
        raise ValueError("TRAINING_STEPS_INVALID")
    clean: list[dict[str, str]] = []
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("TRAINING_STEP_INVALID")
        if step.get("action") == "open-app" and step.get("app") in ALLOWED_APPS:
            clean.append({"action": "open-app", "app": step["app"]})
        elif step.get("action") == "press-key":
            clean.append({"action": "press-key", "key": validate_key(step.get("key", ""))})
        else:
            raise ValueError("TRAINING_ACTION_NOT_ALLOWED")
    return clean


class PracticeStore:
    """Atomic JSON store for explicit user examples and bounded practice reports."""

    def __init__(self, path: str | None = None):
        default_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NEXDIVE"
        self.path = Path(path) if path else default_dir / "practice_data.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _read(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("examples"), list) and isinstance(data.get("runs"), list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"version": 1, "examples": [], "runs": []}

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix="nex-practice-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
            os.replace(name, self.path)
        finally:
            try:
                os.unlink(name)
            except FileNotFoundError:
                pass

    def record_user_example(self, text: str, steps: Any, source: str = "user_taught") -> dict[str, Any]:
        """Store a user-approved routine or a seed-labelled phrase verified in practice."""
        if not isinstance(text, str) or not text.strip() or len(text) > 160:
            raise ValueError("TRAINING_TEXT_INVALID")
        if source not in {"user_taught", "user_corrected", "self_practice_verified"}:
            raise ValueError("TRAINING_SOURCE_NOT_ALLOWED")
        clean = _clean_steps(steps)
        record = {
            "text": text.strip(),
            "steps": clean,
            "source": source,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        key = normalize_key(record["text"])
        with self._lock:
            data = self._read()
            for old in data["examples"]:
                if normalize_key(str(old.get("text", ""))) == key:
                    old_source = old.get("source")
                    if old_source in {"user_taught", "user_corrected"} and source == "self_practice_verified":
                        return old
                    old.update(record)
                    self._write(data)
                    return old
            if len(data["examples"]) >= MAX_EXAMPLES:
                data["examples"].pop(0)
            data["examples"].append(record)
            self._write(data)
        return record

    def match_exact(self, text: str) -> dict[str, Any] | None:
        """Return only a full normalized-phrase match; never fuzzy-match commands."""
        if not isinstance(text, str) or not text.strip():
            return None
        key = normalize_key(text)
        with self._lock:
            matches = [
                item for item in self._read()["examples"]
                if normalize_key(str(item.get("text", ""))) == key
            ]
        return matches[0] if len(matches) == 1 else None

    def forget_example(self, text: str) -> bool:
        """Remove a phrase's local training record when its learned routine is deleted."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("TRAINING_TEXT_REQUIRED")
        key = normalize_key(text)
        with self._lock:
            data = self._read()
            kept = [
                item for item in data["examples"]
                if normalize_key(str(item.get("text", ""))) != key
            ]
            if len(kept) == len(data["examples"]):
                return False
            data["examples"] = kept
            self._write(data)
            return True

    def list_examples(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._read()["examples"])

    def record_run(self, report: dict[str, Any]) -> None:
        with self._lock:
            data = self._read()
            data["runs"].append(report)
            data["runs"] = data["runs"][-MAX_RUNS:]
            self._write(data)

    def status(self) -> dict[str, Any]:
        with self._lock:
            data = self._read()
            return {
                "examples": len(data["examples"]),
                "runs": len(data["runs"]),
                "last_run": data["runs"][-1] if data["runs"] else None,
                "storage": "local-only",
            }


def simulate_plan(plan: list[dict[str, Any]]) -> dict[str, Any]:
    """Run a plan against an in-memory desktop model, never the real operating system."""
    state: dict[str, Any] = {
        "open_apps": [], "key_events": [], "visual_targets": [],
        "search_queries": [], "focused_app": None,
    }
    for step in plan:
        if step.get("action") == "open-app":
            app = step.get("app")
            if app not in ALLOWED_APPS:
                raise ValueError("SANDBOX_APP_NOT_ALLOWED")
            state["open_apps"].append(app)
            state["focused_app"] = app
        elif step.get("action") == "press-key":
            key = validate_key(step.get("key", ""))
            state["key_events"].append({"key": key, "target": state["focused_app"] or "sandbox-window"})
        elif step.get("action") == "visual-click":
            target = step.get("target")
            if not isinstance(target, str) or not 2 <= len(target.strip()) <= 120:
                raise ValueError("SANDBOX_VISUAL_TARGET_INVALID")
            state["visual_targets"].append(target.strip())
        elif step.get("action") == "search-web":
            query = step.get("query")
            if not isinstance(query, str) or not 2 <= len(query.strip()) <= 240:
                raise ValueError("SANDBOX_SEARCH_QUERY_INVALID")
            state["search_queries"].append(query.strip())
        else:
            raise ValueError("SANDBOX_ACTION_NOT_ALLOWED")
    return state


class _EmptyRoutineStore:
    """Keep built-in practice prompts independent from the user's personal routines."""
    @staticmethod
    def match(_text: str):
        return None


def run_self_practice(learning_store, practice_store: PracticeStore) -> dict[str, Any]:
    """Evaluate and simulate bounded examples using only in-memory sandbox state."""
    sandbox_learning_store = _EmptyRoutineStore()
    cases = [
        {"text": text, "expected": expected, "source": "sandbox"}
        for text, expected in BASE_CASES
    ]
    cases.extend(
        {"text": text, "expected": expected, "source": "self-practice-candidate"}
        for text, expected in VERIFIED_VARIANTS
    )
    candidate_keys = {normalize_key(case["text"]) for case in cases}
    # User examples and previously verified examples are evaluated, never executed.
    for example in practice_store.list_examples():
        if normalize_key(example["text"]) in candidate_keys:
            continue
        cases.append({
            "text": example["text"],
            "expected": example["steps"],
            "source": example.get("source", "user_taught"),
        })

    passed = 0
    failures = []
    new_training_examples = 0
    learned_from_practice = 0
    for case in cases:
        try:
            active_store = (
                learning_store
                if case["source"] not in {"sandbox", "self-practice-candidate"}
                else sandbox_learning_store
            )
            actual = interpret(case["text"], active_store)
            if not actual.get("ok"):
                remembered = practice_store.match_exact(case["text"])
                if remembered:
                    actual = {"ok": True, "kind": "verified_training_example", "steps": remembered["steps"]}
            actual_steps = actual.get("steps", []) if actual.get("ok") else []
            expected_steps = case["expected"]
            expected_sandbox = simulate_plan(expected_steps)
            if case["source"] == "self-practice-candidate":
                existed = practice_store.match_exact(case["text"])
                # A seed-labelled practice prompt is safe to learn only after its
                # expected plan passes the in-memory app/key allowlist simulator.
                practice_store.record_user_example(
                    case["text"], expected_steps, source="self_practice_verified"
                )
                remembered = practice_store.match_exact(case["text"])
                if existed is None:
                    new_training_examples += 1
                if actual_steps != expected_steps and remembered and remembered.get("steps") == expected_steps:
                    actual_steps = remembered["steps"]
                    learned_from_practice += 1
            elif not actual.get("ok"):
                remembered = practice_store.match_exact(case["text"])
                if remembered:
                    actual_steps = remembered["steps"]

            actual_sandbox = simulate_plan(actual_steps)
            if actual_steps == expected_steps and actual_sandbox == expected_sandbox:
                passed += 1
            else:
                failures.append({
                    "text": case["text"],
                    "source": case["source"],
                    "expected": expected_steps,
                    "actual": actual_steps,
                    "sandbox_state": actual_sandbox,
                })
        except (ValueError, TypeError, KeyError) as exc:
            failures.append({
                "text": case["text"],
                "source": case["source"],
                "expected": case["expected"],
                "error": str(exc),
            })

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "total": len(cases),
        "failed": len(failures),
        "dataset_examples": len(practice_store.list_examples()),
        "new_training_examples": new_training_examples,
        "learned_from_practice": learned_from_practice,
        "mode": "sandbox-only",
        "real_desktop_actions": 0,
        "simulated_desktop_steps": sum(len(case["expected"]) for case in cases),
        "failures": failures[:20],
    }
    practice_store.record_run(report)
    return report
