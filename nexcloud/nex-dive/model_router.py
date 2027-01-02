"""NEX DIVE local inference gateway.

Connects only to a local llama.cpp server. No cloud API, API key, or Ollama
dependency is used. NEX DIVE owns the agent loop, memory, planning, validation,
and desktop tools; the local open-weight model supplies language reasoning.
"""
from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

DEFAULT_URL = "http://127.0.0.1:8080/v1/chat/completions"
DEFAULT_MODEL = "local-model"


def provider_config(profile: str | None = None) -> dict:
    if profile is not None and profile not in {"planner", "researcher", "critic", "synthesis", "vision"}:
        raise ValueError("허용되지 않은 로컬 모델 역할이야.")
    prefix = f"NEX_DIVE_EXPERT_{profile.upper()}_" if profile else "NEX_DIVE_LOCAL_"
    url = os.environ.get(prefix + "URL", os.environ.get("NEX_DIVE_LOCAL_MODEL_URL", DEFAULT_URL)).strip()
    model = os.environ.get(prefix + "MODEL_ID", os.environ.get("NEX_DIVE_LOCAL_MODEL_ID", DEFAULT_MODEL)).strip()
    from urllib.parse import urlsplit
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.port is None or parsed.path != "/v1/chat/completions"
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError("NEX DIVE는 보안을 위해 로컬 llama.cpp 주소만 허용해.")
    if not model or len(model) > 120:
        raise ValueError("로컬 AI 모델 ID가 올바르지 않아.")
    return {"provider": f"nex-dive-local:{profile}" if profile else "nex-dive-local",
            "model": model, "url": url}


def _request(messages: list[dict], *, timeout: int, json_mode: bool,
             temperature: float, max_tokens: int, image_b64: str | None = None,
             profile: str | None = None) -> str:
    cfg = provider_config(profile)
    safe_messages = list(messages)
    if image_b64:
        if not safe_messages or safe_messages[-1].get("role") != "user":
            raise ValueError("이미지 분석 메시지는 마지막에 사용자 메시지가 있어야 해.")
        last = dict(safe_messages[-1])
        text = last.get("content", "")
        last["content"] = [
            {"type": "text", "text": text if isinstance(text, str) else str(text)},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image_b64}},
        ]
        safe_messages[-1] = last
    payload = {
        "model": cfg["model"],
        "messages": safe_messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    request = Request(
        cfg["url"],
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(
            f"로컬 AI 서버가 HTTP {exc.code}을 반환했어. 모델 서버와 모델의 상태를 확인해 줘."
        ) from exc
    except (URLError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError(
            "로컬 AI 서버에 연결하지 못했어. start_local_ai_server.ps1로 모델 서버를 먼저 실행해 줘."
        ) from exc
    choices = result.get("choices") if isinstance(result, dict) else None
    message = choices[0].get("message") if isinstance(choices, list) and choices else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("로컬 AI가 비어 있는 응답을 반환했어.")
    return content.strip()


def complete(messages: list[dict], *, timeout: int = 90, json_mode: bool = False,
             temperature: float = 0.4, max_tokens: int = 1400,
             profile: str | None = None) -> tuple[str, str]:
    cfg = provider_config(profile)
    return (_request(messages, timeout=timeout, json_mode=json_mode,
                     temperature=temperature, max_tokens=max_tokens, profile=profile),
            cfg["provider"])


def complete_with_image(messages: list[dict], image_b64: str, *, timeout: int = 90,
                        json_mode: bool = False, temperature: float = 0.1,
                        max_tokens: int = 900, profile: str | None = "vision") -> tuple[str, str]:
    cfg = provider_config(profile)
    return (_request(messages, timeout=timeout, json_mode=json_mode,
                     temperature=temperature, max_tokens=max_tokens,
                     image_b64=image_b64, profile=profile), cfg["provider"])
