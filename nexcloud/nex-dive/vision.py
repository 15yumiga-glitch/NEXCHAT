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


def analyze_screen(image, model: str | None = None, timeout: int = 90) -> str:
    """Send a manually captured image only to the local Ollama service."""
    payload = build_vision_payload(image, model)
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
    return text.strip()
