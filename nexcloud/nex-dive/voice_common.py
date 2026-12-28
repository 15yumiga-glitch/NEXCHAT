"""Shared Korean voice-command phrase helpers for NEX DIVE."""
ACTION_ENDINGS = (
    "열어", "열어줘", "열어 줘", "열어주세요", "열어 주세요", "켜", "켜줘", "켜 줘", "켜주세요", "켜 주세요", "실행해", "실행해줘",
    "실행해 줘", "실행해주세요", "실행해 주세요", "시작해", "시작해줘", "시작해 줘", "시작해주세요", "시작해 주세요", "눌러", "눌러줘", "눌러 줘", "눌러주세요", "눌러 주세요",
    "클릭해", "클릭해줘", "클릭해 줘", "클릭해주세요", "클릭해 주세요", "보여줘", "보여 줘", "보여주세요", "보여 주세요", "찾아줘", "찾아 줘", "찾아주세요", "찾아 주세요", "준비해", "준비해줘", "준비해 줘", "준비해주세요", "준비해 주세요", "작업해", "정리해", "정리해 주세요", "요약해", "요약해 주세요", "검색해", "검색해 주세요", "작성해", "작성해 주세요", "입력해", "입력해줘", "입력해 줘", "입력해 주세요", "타이핑해", "타이핑해줘", "타이핑해 줘", "멈춰", "멈춰줘", "멈춰 줘", "중지", "중지해", "중지해줘", "중지해 줘", "취소", "취소해", "취소해줘", "취소해 줘", "그만", "그만해", "그만해줘", "그만해 줘", "가르쳐", "배워", "기억해", "학습해", "수정해", "고쳐",
)
NEGATIVE_ENDINGS = (
    "하지 마", "하지마", "안 돼", "안돼", "말아", "하지 말아", "하지말아",
    "누르지 마", "클릭하지 마", "열지 마", "켜지 마",
    "입력하지 마", "입력하지마", "입력하면 안 돼", "입력하면 안돼",
)

def is_action_ready(text: str) -> bool:
    if not isinstance(text, str):
        return False
    phrase = " ".join(text.strip().lower().split()).rstrip(" .!?。")
    if not phrase or len(phrase) > 300:
        return False
    if any(phrase.endswith(ending) for ending in NEGATIVE_ENDINGS):
        return False
    return any(phrase.endswith(ending) for ending in ACTION_ENDINGS)

def normalize_live_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(text.strip().lower().rstrip(" .!?。").split())

def next_action_segment(previous_text: str, current_text: str) -> str | None:
    current = normalize_live_text(current_text)
    previous = normalize_live_text(previous_text)
    if not current:
        return None
    if previous:
        if not current.startswith(previous):
            return None
        candidate = current[len(previous):].strip()
    else:
        candidate = current
    for connector in ("그리고 ", "그다음 ", "다음으로 ", "이어서 "):
        if candidate.startswith(connector):
            candidate = candidate[len(connector):].strip()
            break
    return candidate if is_action_ready(candidate) else None

def next_learned_trigger(previous_text: str, current_text: str, triggers: list[str]) -> str | None:
    current = normalize_live_text(current_text)
    previous = normalize_live_text(previous_text)
    if not current or (previous and not current.startswith(previous)):
        return None
    if any(current.endswith(ending) for ending in NEGATIVE_ENDINGS):
        return None
    tail = current[len(previous):].strip() if previous else current
    for connector in ("그리고 ", "그다음 ", "다음으로 ", "이어서 "):
        if tail.startswith(connector):
            tail = tail[len(connector):].strip()
            break
    normalized_triggers = sorted(
        {normalize_live_text(trigger) for trigger in triggers if isinstance(trigger, str) and trigger.strip()},
        key=len,
        reverse=True,
    )
    matches = []
    for trigger in normalized_triggers:
        start = 0
        while True:
            position = tail.find(trigger, start)
            if position < 0:
                break
            end = position + len(trigger)
            if end == len(tail) or tail[end].isspace():
                matches.append(trigger)
                break
            start = position + 1
    if not matches or (len(matches) > 1 and len(matches[0]) == len(matches[1])):
        return None
    return matches[0]
