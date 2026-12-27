"""NEX BRAIN: transparent Korean intent and planning core.

This is a small, inspectable symbolic baseline—not a trained neural model.
It uses curated examples plus the user's saved routines. It never executes actions.
"""
from __future__ import annotations
from learning import interpret

STOP_WORDS = ("멈춰", "중지", "취소", "그만")
TEACH_WORDS = ("가르쳐", "배워", "기억해", "학습해")
CORRECT_WORDS = ("아니", "틀렸어", "잘못", "그게 아니라", "수정해")

def think(text: str, store) -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return {"ok": False, "intent": "needs_input", "reply": "무엇을 할지 다시 말해 줘."}
    phrase = " ".join(text.lower().split())
    if any(word in phrase for word in STOP_WORDS):
        return {"ok": True, "intent": "stop", "reply": "중지 요청을 확인했어. 새 작업은 시작하지 않을게.", "plan": []}
    if any(word in phrase for word in CORRECT_WORDS):
        return {"ok": True, "intent": "correction", "reply": "수정할 내용을 이해할 수 있게 올바른 작업을 다시 알려 줘.", "requires_teaching": True, "plan": []}
    if any(word in phrase for word in TEACH_WORDS):
        return {"ok": True, "intent": "teach", "reply": "배울 작업의 이름과 허용된 앱 실행 순서를 알려 줘.", "requires_teaching": True, "plan": []}
    result = interpret(text, store)
    if result.get("ok"):
        steps = result["steps"]
        return {
            "ok": True,
            "intent": "reuse_learned_task" if result["kind"] == "learned_task" else "open_app",
            "reply": "저장된 작업 순서를 찾았어." if result["kind"] == "learned_task" else "앱 실행 요청으로 이해했어.",
            "plan": [{"action": step["action"], "app": step["app"], "risk": "low", "approval": "not_required"} for step in steps],
            "execution": "not_started",
        }
    return {"ok": False, "intent": "unknown", "reply": "아직 정확히 이해하지 못했어. 원하는 결과를 조금 더 구체적으로 알려 줘.", "plan": []}
