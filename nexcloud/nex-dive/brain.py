"""NEX BRAIN: transparent Korean intent and planning core.

The baseline combines curated Korean examples with user-taught routines.
It is an inspectable symbolic system, not neural-network fine-tuning.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from learning import interpret, normalize

STOP_WORDS = ("멈춰", "중지", "취소", "그만")
TEACH_WORDS = ("가르쳐", "배워", "기억해", "학습해")
CORRECT_WORDS = ("아니", "틀렸어", "잘못", "그게 아니라", "수정해", "고쳐")
VISUAL_CLICK_WORDS = ("클릭", "눌러", "click", "tap", "매칭해", "매칭 해", "매칭을 해", "매칭 시작", "매칭 찾아", "상대 찾아", "매치 찾아")
VISUAL_CLICK_NEGATIVE = ("클릭하지 마", "클릭 하지 마", "누르지 마", "눌러 주지 마", "눌러주지 마", "누르면 안 돼", "누르면 안돼", "클릭하면 안 돼", "클릭하면 안돼", "do not click", "dont click", "don't click", "never click")


def wants_visual_click(text: str) -> bool:
    phrase = normalize(text)
    return any(word in phrase for word in VISUAL_CLICK_WORDS) and not any(word in phrase for word in VISUAL_CLICK_NEGATIVE)

DATASET = Path(__file__).parent / "training" / "basic_ko.json"


def load_examples() -> list[dict]:
    try:
        data = json.loads(DATASET.read_text(encoding="utf-8"))
        examples = data.get("examples", [])
        return [item for item in examples if isinstance(item, dict) and isinstance(item.get("text"), str)]
    except (OSError, json.JSONDecodeError, AttributeError):
        return []


SEARCH_ENDINGS = ("검색해 줘", "검색해줘", "검색해 봐", "검색해봐", "검색해", "검색", "찾아 줘", "찾아줘", "찾아 봐", "찾아봐")


def extract_web_search_query(text: str) -> str | None:
    """Extract an explicit web-search request without guessing missing topics."""
    if not isinstance(text, str):
        return None
    raw = " ".join(text.strip().split())
    if not raw or len(raw) > 500:
        return None
    query = None
    for ending in SEARCH_ENDINGS:
        if raw.lower().endswith(ending.lower()):
            query = raw[:-len(ending)].strip(" \t:：,，")
            break
    if query is None:
        match = re.match(r"^(?:검색해\s*줘|검색해줘|검색해|검색|찾아봐|찾아줘)\s+(.+)$", raw, re.IGNORECASE)
        if match:
            query = match.group(1).strip()
    if not query:
        return None
    query = re.sub(r"^(?:구글|인터넷|웹|브라우저)(?:에서|로)\s*", "", query, flags=re.IGNORECASE)
    query = re.sub(r"^(?:검색창에|검색창에서)\s*", "", query).strip(" \t:：,，")
    if len(query) < 2 or len(query) > 240 or any(ord(char) < 32 for char in query):
        return None
    return query


def think(text: str, store, practice_store=None) -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return {"ok": False, "intent": "needs_input", "reply": "무엇을 할지 다시 말해 줘.", "plan": []}
    phrase = normalize(text)
    if any(word in phrase for word in STOP_WORDS):
        return {"ok": True, "intent": "stop", "reply": "중지 요청을 확인했어. 새 작업은 시작하지 않을게.", "plan": []}
    if any(word in phrase for word in CORRECT_WORDS):
        return {"ok": True, "intent": "correction", "reply": "수정할 작업의 이름과 올바른 앱 실행 순서를 다시 가르쳐 줘.", "requires_teaching": True, "plan": []}
    if any(word in phrase for word in TEACH_WORDS):
        return {"ok": True, "intent": "teach", "reply": "가르치기 버튼에서 작업 이름과 앱 실행 순서를 저장해 줘.", "requires_teaching": True, "plan": []}
    search_query = extract_web_search_query(text)
    if search_query:
        return {"ok": True, "intent": "web_search", "reply": f"웹에서 '{search_query}'를 검색할게.", "plan": [{"action": "search-web", "query": search_query, "risk": "low", "approval": "user_requested"}], "execution": "not_started"}
    # Curated examples are loaded from the versioned starter dataset.
    for example in load_examples():
        sample = normalize(example["text"])
        if phrase == sample and example.get("intent") == "open_app" and example.get("app"):
            app = example["app"]
            return {"ok": True, "intent": "open_app", "reply": "기본 한국어 학습 예시와 일치했어.", "plan": [{"action": "open-app", "app": app, "risk": "low", "approval": "not_required"}], "execution": "not_started"}

    result = interpret(text, store)
    remembered = practice_store.match_exact(text) if practice_store is not None else None
    # A user-taught routine takes priority. Otherwise, an exact self-practice
    # example can correct a phrase the general rule parser does not understand.
    if remembered and (
        remembered.get("source") == "self_practice_verified"
        and result.get("kind") != "learned_task"
    ):
        result = {
            "ok": True,
            "kind": "verified_training_example",
            "trigger": remembered.get("text"),
            "steps": remembered.get("steps", []),
        }
    elif not result.get("ok") and remembered:
        result = {
            "ok": True,
            "kind": "verified_training_example",
            "trigger": remembered.get("text"),
            "steps": remembered.get("steps", []),
        }
    if result.get("ok"):
        if result.get("kind") == "no_action":
            return {"ok": True, "intent": "no_action", "reply": "실행하지 말라는 뜻으로 이해했어. 아무 앱도 열지 않을게.", "plan": []}
        steps = result["steps"]
        plan = []
        for step in steps:
            if step["action"] == "press-key":
                plan.append({"action": "press-key", "key": step["key"], "risk": "medium", "approval": "required"})
            else:
                plan.append({"action": "open-app", "app": step["app"], "risk": "low", "approval": "not_required"})
        has_key = any(step["action"] == "press-key" for step in steps)
        return {
            "ok": True,
            "intent": "reuse_learned_task" if result["kind"] == "learned_task" else ("press_key" if has_key else "open_app"),
            "trigger": result.get("trigger"),
            "reply": (
                "저장된 작업 순서를 찾았어." if result["kind"] == "learned_task"
                else "자가 연습에서 검증된 표현을 찾았어." if result["kind"] == "verified_training_example"
                else ("키 입력 요청으로 이해했어. 실행 전에 확인할게." if has_key else "앱 실행 요청으로 이해했어.")
            ),
            "plan": plan,
            "execution": "not_started",
        }
    return {"ok": False, "intent": "unknown", "reply": "아직 정확히 이해하지 못했어. 가르치기 버튼으로 새 작업을 알려 줄 수 있어.", "plan": []}
