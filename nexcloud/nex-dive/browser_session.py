"""Explicit opt-in setup for a dedicated, user-managed Chromium login profile."""
from __future__ import annotations
import os
from pathlib import Path

def profile_path() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NEXDIVE" / "browser-profile"
    root.mkdir(parents=True, exist_ok=True)
    return root

def open_login_browser() -> dict:
    """Open a visible dedicated browser so the user can sign in themselves."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("브라우저 패키지가 없어. requirements-browser.txt 설치가 필요해.") from exc
    profile = profile_path()
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile), headless=False, accept_downloads=False,
            service_workers="block", viewport={"width": 1365, "height": 900})
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=20000)
        try:
            page.wait_for_event("close", timeout=24 * 60 * 60 * 1000)
        except Exception:
            pass
        context.close()
    return {"ok": True, "profile": str(profile), "message": "전용 브라우저를 닫았어. 다음 웹 읽기부터 이 로그인 세션을 선택적으로 사용할 수 있어."}
