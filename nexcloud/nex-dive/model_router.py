"""Provider router for NEX DIVE: local Ollama or an optional OpenAI-compatible endpoint.

Credentials are read only from environment variables and are never persisted by this module.
"""
from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "llama3.2:3b"


def provider_config() -> dict:
    provider = os.environ.get("NEX_DIVE_AI_PROVIDER", "ollama").strip().lower()
    if provider not in {"ollama", "openai-compatible"}:
        raise ValueError("NEX_DIVE_AI_PROVIDER must be ollama or openai-compatible.")
    model = os.environ.get("NEX_DIVE_CHAT_MODEL", DEFAULT_MODEL).strip()
    if not model or len(model) > 120:
        raise ValueError("NEX_DIVE_CHAT_MODEL is invalid.")
    if provider == "openai-compatible":
        base = os.environ.get("NEX_DIVE_API_BASE_URL", "").strip().rstrip("/")
        key = os.environ.get("NEX_DIVE_API_KEY", "").strip()
        if not base.startswith(("https://", "http://")):
            raise ValueError("Set NEX_DIVE_API_BASE_URL to your provider's chat-completions base URL.")
        if not key:
            raise ValueError("NEX_DIVE_API_KEY is missing. Set it in your local environment; do not put it in source code.")
        return {"provider": provider, "model": model, "url": base, "key": key}
    return {"provider": provider, "model": model, "url": OLLAMA_URL, "key": ""}


def complete(messages: list[dict], *, timeout: int = 90, json_mode: bool = False,
             temperature: float = 0.4) -> tuple[str, str]:
    cfg = provider_config()
    if cfg["provider"] == "ollama":
        payload = {"model": cfg["model"], "stream": False, "messages": messages,
                   "options": {"temperature": temperature}}
        if json_mode:
            payload["format"] = "json"
        headers = {"Content-Type": "application/json"}
        url = cfg["url"]
    else:
        payload = {"model": cfg["model"], "stream": False, "messages": messages,
                   "temperature": temperature}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + cfg["key"]}
        url = cfg["url"]
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers=headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Never include request headers or credentials in the error.
        raise RuntimeError(f"AI provider returned HTTP {exc.code}. Check provider URL, model and account access.") from exc
    except (URLError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RuntimeError("AI provider connection or response failed. Check local service/network settings.") from exc
    if cfg["provider"] == "ollama":
        message = result.get("message") if isinstance(result, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
    else:
        choices = result.get("choices") if isinstance(result, dict) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices else None
        content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("AI provider returned an empty or unsupported response.")
    return content.strip(), cfg["provider"]
