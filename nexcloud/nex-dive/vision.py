"""Optional local-only visual analysis through an Ollama vision model."""
from __future__ import annotations

import base64
import io
import json
import os
import re
from urllib.request import Request, urlopen
from urllib.error import URLError

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "qwen2.5vl:3b"


def vision_model_available(timeout: float = 1.2) -> bool:
    """Check whether the configured local Ollama vision model is already installed."""
    request = Request("http://127.0.0.1:11434/api/tags", headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, OSError, json.JSONDecodeError, UnicodeDecodeError):
        return False
    models = payload.get("models", []) if isinstance(payload, dict) else []
    expected = os.environ.get("NEX_DIVE_VISION_MODEL", DEFAULT_MODEL)
    for item in models:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("model")
        if isinstance(name, str) and name == expected:
            return True
    return False


def image_to_base64(image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def build_vision_payload(image, model: str | None = None) -> dict:
    selected_model = model or os.environ.get("NEX_DIVE_VISION_MODEL", DEFAULT_MODEL)
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", selected_model):
        raise ValueError("Invalid local vision model name.")
    return {
        "model": selected_model,
        "stream": False,
        "messages": [{
            "role": "user",
            "content": (
                "이 스크린샷에 보이는 앱과 화면 요소를 한국어로 간단히 설명해 줘. "
                "확실하지 않은 내용은 추측하지 말고, 클릭이나 키 입력을 실행하지 마."
            ),
            "images": [image_to_base64(image)],
        }],
        "options": {"temperature": 0.1},
    }


def _post_ollama(payload: dict, timeout: int = 90) -> dict:
    request = Request(
        OLLAMA_CHAT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (URLError, OSError) as exc:
        raise RuntimeError(
            "로컬 Ollama에 연결할 수 없어. Ollama를 실행하고 비전 모델을 설치해 줘."
        ) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError("로컬 비전 모델의 응답을 읽지 못했어.") from exc
    if not isinstance(result, dict):
        raise RuntimeError("로컬 비전 모델 응답 형식이 올바르지 않아.")
    message = result.get("message")
    if not isinstance(message, dict):
        raise RuntimeError("로컬 비전 모델 응답에 메시지가 없어.")
    text = message.get("content", "")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("비전 모델이 설명을 반환하지 않았어.")
    return {"text": text.strip()}


def analyze_screen(image, model: str | None = None, timeout: int = 90) -> str:
    """Send a manually captured image only to the local Ollama service."""
    result = _post_ollama(build_vision_payload(image, model), timeout)
    return result["text"]


def locate_click_target(image, instruction: str, model: str | None = None, timeout: int = 90) -> dict:
    """Ask the local vision model for a pixel target; never clicks by itself."""
    if not isinstance(instruction, str) or not instruction.strip() or len(instruction) > 300:
        raise ValueError("클릭할 대상 설명을 입력해 줘.")
    payload = build_vision_payload(image, model)
    width, height = image.size
    payload["format"] = "json"
    payload["messages"][0]["content"] = (
        f"화면 크기는 가로 {width}, 세로 {height} 픽셀이야. 사용자의 요청은 "
        f"'{instruction}'이야. 요청한 요소가 화면에 명확히 보일 때만 그 요소의 "
        "중심 좌표를 원본 이미지 픽셀 기준으로 찾아. 클릭은 실행하지 마. "
        'JSON만 반환해: {"found":true,"x":123,"y":456,"reason":"짧은 근거"} '
        '찾지 못했으면 {"found":false,"reason":"찾지 못한 이유"}'
    )
    result = _post_ollama(payload, timeout)
    try:
        target = json.loads(result["text"])
    except json.JSONDecodeError as exc:
        raise RuntimeError("비전 모델이 클릭 위치를 JSON으로 반환하지 않았어.") from exc
    if not isinstance(target, dict) or not isinstance(target.get("found"), bool):
        raise RuntimeError("비전 모델의 클릭 위치 형식이 올바르지 않아.")
    if not target["found"]:
        return {"found": False, "reason": str(target.get("reason", "대상을 찾지 못했어."))[:240]}
    x, y = target.get("x"), target.get("y")
    if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, int) or not isinstance(y, int):
        raise RuntimeError("비전 모델이 올바른 픽셀 좌표를 반환하지 않았어.")
    if not (0 <= x < width and 0 <= y < height):
        raise RuntimeError("비전 모델이 화면 밖 좌표를 반환했어. 다시 캡처해 줘.")
    return {"found": True, "x": x, "y": y, "reason": str(target.get("reason", ""))[:240]}
