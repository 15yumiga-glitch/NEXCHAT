"""Runtime diagnostics for the local NEX DIVE inference gateway."""
from __future__ import annotations

from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from model_router import provider_config

ROLES = ("default", "planner", "researcher", "critic", "synthesis", "vision")


def _probe(url: str, timeout: float = 1.0) -> dict:
    health_url = url.split("/v1/")[0] + "/health"
    request = Request(health_url, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return {"available": 200 <= response.status < 300, "http_status": response.status}
    except HTTPError as exc:
        return {"available": False, "http_status": exc.code, "error": "HTTP_ERROR"}
    except (URLError, OSError, TimeoutError):
        return {"available": False, "error": "UNREACHABLE"}


def collect_diagnostics() -> dict:
    """Report effective local model routes without exposing secrets or user data."""
    routes = {}
    for role in ROLES:
        profile = None if role == "default" else role
        try:
            config = provider_config(profile)
            routes[role] = {
                "provider": config["provider"],
                "model": config["model"],
                "endpoint": config["url"],
                **_probe(config["url"]),
            }
        except (ValueError, TypeError) as exc:
            routes[role] = {"available": False, "error": str(exc)}
    distinct = {item.get("endpoint") for item in routes.values() if item.get("endpoint")}
    return {
        "ok": True,
        "mode": "local-only",
        "model_server_count": len(distinct),
        "independent_role_servers": len(distinct) > 1,
        "routes": routes,
        "notes": [
            "역할별 주소가 같으면 같은 모델 서버를 공유해.",
            "서버 상태 확인은 각 주소의 /health 응답만 검사하며 모델 추론 성공까지 보장하지 않아.",
            "서버 주소는 loopback 로컬 주소만 허용돼.",
        ],
    }
