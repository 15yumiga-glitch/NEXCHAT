"""Persistent, bounded learning for NEX DIVE."""
from __future__ import annotations
import json, os, re, tempfile, threading
from pathlib import Path
from typing import Any
from screen_control import validate_key

ALLOWED_APPS = {"calculator": ["calc.exe"], "notepad": ["notepad.exe"], "paint": ["mspaint.exe"], "explorer": ["explorer.exe"]}
APP_ALIASES = {"계산기": "calculator", "calculator": "calculator", "메모장": "notepad", "notepad": "notepad", "그림판": "paint", "paint": "paint", "파일 탐색기": "explorer", "탐색기": "explorer", "explorer": "explorer"}
MAX_TASKS, MAX_STEPS, MAX_TEXT = 100, 8, 160


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def normalize_key(text: str) -> str:
    """Normalize trigger identity while ignoring optional whitespace."""
    return re.sub(r"\s+", "", normalize(text))


APP_LABELS = {
    "메모장": "notepad", "notepad": "notepad",
    "계산기": "calculator", "calculator": "calculator",
    "그림판": "paint", "paint": "paint",
    "파일 탐색기": "explorer", "탐색기": "explorer", "explorer": "explorer",
}
KEY_LABELS = {
    "enter": "ENTER", "엔터": "ENTER", "엔터키": "ENTER",
    "tab": "TAB", "탭": "TAB", "esc": "ESC", "이스케이프": "ESC",
    "위쪽": "UP", "위 화살표": "UP", "up": "UP",
    "아래쪽": "DOWN", "아래 화살표": "DOWN", "down": "DOWN",
    "왼쪽": "LEFT", "왼쪽 화살표": "LEFT", "left": "LEFT",
    "오른쪽": "RIGHT", "오른쪽 화살표": "RIGHT", "right": "RIGHT",
}


def parse_routine_steps(raw: str) -> list[dict[str, str]]:
    """Parse a user-authored sequence; reject unknown actions instead of guessing."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("STEP_SEQUENCE_REQUIRED")
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    if not items:
        raise ValueError("STEP_SEQUENCE_REQUIRED")
    if not 1 <= len(items) <= MAX_STEPS:
        raise ValueError("STEP_COUNT")
    steps = []
    for item in items:
        if item in APP_LABELS:
            steps.append({"app": APP_LABELS[item]})
        elif item in KEY_LABELS:
            steps.append({"key": KEY_LABELS[item]})
        else:
            raise ValueError(f"UNKNOWN_STEP:{item}")
    return steps


class LearningStore:
    """JSON-backed routine store; a lock prevents concurrent request corruption."""
    def __init__(self, path: str | None = None):
        default = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NEXDIVE" / "learned_tasks.json"
        self.path = Path(path) if path else default
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _read(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("tasks"), list): return data
        except (OSError, json.JSONDecodeError): pass
        return {"version": 1, "tasks": []}

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix="nexdive-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(name, self.path)
        finally:
            try: os.unlink(name)
            except FileNotFoundError: pass

    def list_tasks(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._read()["tasks"]

    def forget(self, trigger: str) -> bool:
        """Remove one learned routine by its normalized trigger."""
        if not isinstance(trigger, str) or not trigger.strip():
            raise ValueError("TRIGGER_REQUIRED")
        key = normalize_key(trigger)
        with self._lock:
            data = self._read()
            kept = [task for task in data["tasks"] if normalize_key(task.get("trigger", "")) != key]
            if len(kept) == len(data["tasks"]):
                return False
            data["tasks"] = kept
            self._write(data)
            return True

    def teach(self, trigger: str, steps: list[dict[str, str]]) -> dict[str, Any]:
        if not isinstance(trigger, str): raise ValueError("TRIGGER_REQUIRED")
        trigger = trigger.strip()
        if not trigger or len(trigger) > MAX_TEXT: raise ValueError("TRIGGER_LENGTH")
        if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS: raise ValueError("STEP_COUNT")
        clean = []
        for step in steps:
            if not isinstance(step, dict) or len(step) != 1:
                raise ValueError("INVALID_STEP")
            if "app" in step:
                app = step["app"]
                if app not in ALLOWED_APPS: raise ValueError("APP_NOT_ALLOWED")
                clean.append({"action": "open-app", "app": app})
            elif "key" in step:
                try: key = validate_key(step["key"])
                except (TypeError, ValueError): raise ValueError("KEY_NOT_ALLOWED")
                clean.append({"action": "press-key", "key": key})
            else:
                raise ValueError("ACTION_NOT_ALLOWED")
        with self._lock:
            data, key = self._read(), normalize_key(trigger)
            task = {"trigger": trigger, "steps": clean}
            for old in data["tasks"]:
                if normalize_key(old.get("trigger", "")) == key:
                    old.update(task); self._write(data); return old
            if len(data["tasks"]) >= MAX_TASKS: raise ValueError("TASK_LIMIT")
            data["tasks"].append(task); self._write(data); return task

    def match(self, utterance: str) -> dict[str, Any] | None:
        phrase = re.sub(r"\s+", "", normalize(utterance))
        matches = []
        for task in self.list_tasks():
            trigger = re.sub(r"\s+", "", normalize(task.get("trigger", "")))
            if trigger and trigger in phrase:
                matches.append((len(trigger), task))
        if not matches:
            return None
        matches.sort(key=lambda item: item[0], reverse=True)
        # Prefer the most specific learned phrase; avoid guessing on equal-length ties.
        if len(matches) > 1 and matches[0][0] == matches[1][0]:
            return None
        return matches[0][1]


ACTION_WORDS = ("열", "켜", "실행", "띄우", "시작", "open", "launch")
KEY_ALIASES = {"엔터키": "ENTER", "엔터": "ENTER", "enter": "ENTER", "탭": "TAB", "tab": "TAB", "이스케이프": "ESC", "esc": "ESC", "위쪽": "UP", "위 화살표": "UP", "아래쪽": "DOWN", "아래 화살표": "DOWN", "왼쪽": "LEFT", "왼쪽 화살표": "LEFT", "오른쪽": "RIGHT", "오른쪽 화살표": "RIGHT"}
KEY_NEGATIVE = re.compile(r"(?:누르지\s*마|누르지\s*않|누르면\s*안\s*(?:돼|되))")
NEGATIVE_ACTION = re.compile(r"^\s*(?:안\s*(?:열|켜|실행|띄우|시작)|(?:열|켜|실행|띄우|시작)지\s*(?:마|않)|(?:열|켜|실행|띄우|시작)하지\s*(?:마|않)|(?:열|켜|실행|띄우|시작)면\s*안\s*(?:돼|되|됨)|하지\s*마)")


def requested_apps(utterance: str) -> tuple[list[str], bool]:
    """Extract explicitly requested allowlisted apps in spoken order.

    Returns (apps, saw_app_mention). A negated mention is not launched.
    """
    phrase = normalize(utterance)
    target = phrase.rsplit("말고", 1)[-1].strip()
    if not any(word in target for word in ACTION_WORDS):
        return [], False
    mentions = []
    aliases = sorted(APP_ALIASES.items(), key=lambda item: len(item[0]), reverse=True)
    for alias, app in aliases:
        start = 0
        while True:
            index = target.find(alias, start)
            if index < 0:
                break
            end = index + len(alias)
            mentions.append((index, -len(alias), end, app, bool(NEGATIVE_ACTION.search(target[end:]))))
            start = end
    mentions.sort()
    selected = []
    occupied_until = -1
    saw = bool(mentions)
    for index, _neg_length, end, app, negated in mentions:
        if index < occupied_until:
            continue
        occupied_until = end
        if not negated and app not in selected:
            selected.append(app)
    return selected, saw




def requested_key(utterance: str) -> str | None:
    phrase = normalize(utterance)
    aliases = sorted(KEY_ALIASES.items(), key=lambda item: len(item[0]), reverse=True)
    found = next((key for alias, key in aliases if alias in phrase), None)
    if not found or not any(word in phrase for word in ("눌러", "누르", "press")):
        return None
    if KEY_NEGATIVE.search(phrase):
        return ""
    return found

def interpret(utterance: str, store: LearningStore) -> dict[str, Any]:
    if not isinstance(utterance, str) or not utterance.strip() or len(utterance) > 500:
        return {"ok": False, "status": "needs_input", "message": "말을 다시 입력해 주세요."}
    phrase = normalize(utterance)
    task = store.match(phrase)
    if task: return {"ok": True, "kind": "learned_task", "trigger": task["trigger"], "steps": task["steps"]}

    key = requested_key(phrase)
    apps, saw_app = requested_apps(phrase)
    if key == "":
        if apps:
            return {"ok": True, "kind": "action", "steps": [{"action": "open-app", "app": app} for app in apps]}
        return {"ok": True, "kind": "no_action", "steps": []}
    if key:
        if apps:
            target = phrase.rsplit("말고", 1)[-1].strip()
            key_positions = [target.find(alias) for alias in KEY_ALIASES if alias in target]
            key_position = min(key_positions) if key_positions else len(target)
            ordered = []
            for app in apps:
                aliases = [alias for alias, app_name in APP_ALIASES.items() if app_name == app and alias in target]
                app_position = min((target.find(alias) for alias in aliases), default=len(target))
                ordered.append((app_position, {"action": "open-app", "app": app}))
            ordered.append((key_position, {"action": "press-key", "key": key}))
            ordered.sort(key=lambda item: item[0])
            return {"ok": True, "kind": "action", "steps": [step for _position, step in ordered]}
        return {"ok": True, "kind": "action", "steps": [{"action": "press-key", "key": key}]}
    if apps:
        return {"ok": True, "kind": "action", "steps": [{"action": "open-app", "app": app} for app in apps]}
    if saw_app:
        return {"ok": True, "kind": "no_action", "steps": []}
    return {"ok": False, "status": "unknown_intent", "message": "아직 배우지 않은 작업이에요. 안전한 앱 실행 루틴으로 가르칠 수 있어요."}
