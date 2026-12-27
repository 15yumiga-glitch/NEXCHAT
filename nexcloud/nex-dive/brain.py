"""NEX BRAIN: transparent Korean intent and planning core.

The baseline combines curated Korean examples with user-taught routines.
It is an inspectable symbolic system, not neural-network fine-tuning.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from learning import APP_ALIASES, interpret, normalize

STOP_WORDS = ("멈춰", "중지", "취소", "그만")
TEACH_WORDS = ("가르쳐", "배워", "기억해", "학습해")
CORRECT_WORDS = ("아니", "틀렸어", "잘못", "그게 아니라", "수정해")
DATASET = Path(__file__).parent / "training" / "basic_ko.json"
NEGATIVE_ACTION = re.compile(r"^\s*(?:안\s*(?:열|켜|실행|띄우)|(?:열|켜|실행)지\s*(?:마|않)|하지\s*마)")


def load_examples() -> list[dict]:
    try:
        data = json.loads(DATASET.read_text(encoding="utf-8"))
        examples = data.get("examples", [])
        return [item for item in examples if isinstance(item, dict) and isinstance(item.get("text"), str)]
    except (OSError, json.JSONDecodeError, AttributeError):
        return []


def _negative_app_request(phrase: str) -> bool:
    phrase = phrase.rsplit("말고", 1)[-1].strip()
    for alias in sorted(APP_ALIASES, key=len, reverse=True):
        if alias in phrase:
            tail = phrase.split(alias, 1)[1]
            if NEGATIVE_ACTION.search(tail):
                return True
    return False


def think(text: str, store) -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return {"ok": False, "intent": "needs_input", "reply": "무엇을 할지 다시 말해 줘.", "plan": []}
    phrase = normalize(text)
    if any(word in phrase for word in STOP_WORDS):
        return {"ok": True, "intent": "stop", "reply": "중지 요청을 확인했어. 새 작업은 시작하지 않을게.", "plan": []}
    if any(word in phrase for word in CORRECT_WORDS):
        return {"ok": True, "intent": "correction", "reply": "수정할 작업의 이름과 올바른 앱 실행 순서를 다시 가르쳐 줘.", "requires_teaching": True, "plan": []}
    if any(word in phrase for word in TEACH_WORDS):
        return {"ok": True, "intent": "teach", "reply": "가르치기 버튼에서 작업 이름과 앱 실행 순서를 저장해 줘.", "requires_teaching": True, "plan": []}
    if _negative_app_request(phrase):
        return {"ok": True, "intent": "no_action", "reply": "실행하지 말라는 뜻으로 이해했어. 아무 앱도 열지 않을게.", "plan": []}

    # Curated examples are loaded from the versioned starter dataset.
    for example in load_examples():
        sample = normalize(example["text"])
        if phrase == sample and example.get("intent") == "open_app" and example.get("app"):
            app = example["app"]
            return {"ok": True, "intent": "open_app", "reply": "기본 한국어 학습 예시와 일치했어.", "plan": [{"action": "open-app", "app": app, "risk": "low", "approval": "not_required"}], "execution": "not_started"}

    result = interpret(text, store)
    if result.get("ok"):
        steps = result["steps"]
        return {
            "ok": True,
            "intent": "reuse_learned_task" if result["kind"] == "learned_task" else "open_app",
            "trigger": result.get("trigger"),
            "reply": "저장된 작업 순서를 찾았어." if result["kind"] == "learned_task" else "앱 실행 요청으로 이해했어.",
            "plan": [{"action": step["action"], "app": step["app"], "risk": "low", "approval": "not_required"} for step in steps],
            "execution": "not_started",
        }
    return {"ok": False, "intent": "unknown", "reply": "아직 정확히 이해하지 못했어. 가르치기 버튼으로 새 작업을 알려 줄 수 있어.", "plan": []}
