"""End-to-end smoke tests for configured local NEX DIVE model routes."""
from __future__ import annotations

from datetime import datetime, timezone

from model_router import complete, provider_config

ALLOWED_ROLES = ("planner", "researcher", "critic", "synthesis", "vision")
SMOKE_PROMPT = "간단히 연결 상태를 확인하고 정확히 'NEX DIVE 연결 정상'이라고 답해."


def run_model_smoke_test(roles: list | None = None, timeout: int = 30) -> dict:
    """Run a tiny real inference request against the default route and selected roles.

    This deliberately runs sequentially so several configured local models do not
    compete for the user's limited RAM/VRAM at the same time.
    """
    if roles is None:
        selected_roles = ["default"]
    elif not isinstance(roles, list) or len(roles) > len(ALLOWED_ROLES):
        raise ValueError("검사 역할은 최대 5개까지 지정할 수 있어.")
    else:
        if any(not isinstance(role, str) or role not in ALLOWED_ROLES for role in roles):
            raise ValueError("허용되지 않은 모델 역할이 포함되어 있어.")
        selected_roles = list(dict.fromkeys(["default", *roles]))

    results = []
    for role in selected_roles:
        profile = None if role == "default" else role
        try:
            config = provider_config(profile)
            answer, provider = complete(
                [{"role": "user", "content": SMOKE_PROMPT}],
                timeout=timeout,
                temperature=0.0,
                max_tokens=48,
                profile=profile,
            )
            results.append({
                "role": role,
                "ok": bool(answer.strip()),
                "provider": provider,
                "model": config["model"],
                "endpoint": config["url"],
                "reply": answer[:240],
            })
        except (RuntimeError, ValueError, TypeError) as exc:
            results.append({
                "role": role,
                "ok": False,
                "error": str(exc)[:400],
            })

    passed = sum(1 for item in results if item["ok"])
    return {
        "ok": passed == len(results),
        "mode": "local-inference-smoke-test",
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "total": len(results),
        "results": results,
        "notes": [
            "이 검사는 실제 텍스트 추론 요청을 보내므로 /health 확인보다 강한 연결 검사야.",
            "vision 역할도 텍스트 연결만 검사하며 이미지 이해 성능까지 검증하지는 않아.",
            "역할은 순차 검사해 메모리 사용량 급증을 줄여.",
        ],
    }
