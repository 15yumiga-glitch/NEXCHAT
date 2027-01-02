"""Safe public-web HTML reader with bounded extraction and SSRF protections."""
from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError
import ipaddress
import socket
import time
import os

MAX_BYTES = 1_500_000
MAX_TEXT = 50_000
BLOCKED = {"localhost", "localhost.localdomain"}


def _validate_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("HTTP 또는 HTTPS 웹페이지 주소만 읽을 수 있어.")
    if parsed.username or parsed.password or parsed.port not in (None, 80, 443):
        raise ValueError("인증 정보나 비표준 포트가 포함된 주소는 허용하지 않아.")
    host = parsed.hostname.rstrip(".").lower()
    if host in BLOCKED or host.endswith((".localhost", ".local", ".internal", ".test")):
        raise ValueError("로컬 또는 내부 네트워크 주소는 읽을 수 없어.")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)]
        except (OSError, ValueError):
            raise ValueError("웹페이지 호스트 주소를 확인할 수 없어.")
    if not addresses or any(not addr.is_global for addr in addresses):
        raise ValueError("공개 인터넷 주소가 아닌 호스트는 읽을 수 없어.")
    return url


class _SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_url(urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "canvas", "nav", "footer", "header", "form"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []
        self.in_title = False
        self.title_parts = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            if href: self.links.append(href)
        if tag in self.SKIP: self.skip += 1
        if tag == "title": self.in_title = True
        if tag in {"p", "br", "div", "article", "section", "h1", "h2", "h3", "li"}:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip: self.skip -= 1
        if tag == "title": self.in_title = False
        if tag in {"p", "br", "div", "article", "section", "h1", "h2", "h3", "li"}:
            self.parts.append("\n")
    def handle_data(self, data):
        value = " ".join(data.split())
        if not value: return
        if self.in_title: self.title_parts.append(value)
        if not self.skip: self.parts.append(value)




def _extract_rendered_content(page) -> tuple[str, str]:
    """Prefer the article/main region and discard common page chrome."""
    result = page.evaluate("""() => {
      const selectors = ['main', 'article', '[role="main"]', '#content', '.content', '.post-content'];
      let root = null;
      for (const selector of selectors) {
        const candidate = document.querySelector(selector);
        if (candidate && (candidate.innerText || '').trim().length > 120) {
          root = candidate;
          break;
        }
      }
      const source = root || document.body;
      if (!source) return {title: document.title || '', text: ''};
      const clone = source.cloneNode(true);
      clone.querySelectorAll('nav, footer, header, aside, form, script, style, noscript, [aria-hidden="true"], [hidden]')
        .forEach(node => node.remove());
      clone.querySelectorAll('*').forEach(node => {
        const style = window.getComputedStyle(node);
        if (style.display === 'none' || style.visibility === 'hidden') node.remove();
      });
      return {title: document.title || '', text: clone.innerText || clone.textContent || ''};
    }""")
    return str(result.get("title", ""))[:300], str(result.get("text", ""))


def _read_with_browser(url: str, timeout: int = 20) -> dict:
    """Render JS pages and perform bounded incremental scrolling for lazy/infinite content."""
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "이 페이지는 JavaScript 렌더링이 필요해. 선택 브라우저 기능을 설치하려면 "
            "requirements-browser.txt 설치 후 'python -m playwright install chromium'을 실행해 줘."
        ) from exc

    _validate_url(url)
    started = time.monotonic()
    max_seconds = max(8, min(int(os.environ.get('NEX_DIVE_MAX_READ_SECONDS', '60')), 90, max(int(timeout), 8)))
    max_scroll_rounds = max(5, min(int(os.environ.get('NEX_DIVE_MAX_SCROLL_ROUNDS', '30')), 40))
    with sync_playwright() as playwright:
        browser = None
        persistent = os.environ.get('NEX_DIVE_ENABLE_BROWSER_SESSION', '').strip() == '1'
        profile_dir = os.environ.get('NEX_DIVE_BROWSER_PROFILE', '').strip()
        if persistent and not profile_dir:
            raise RuntimeError('로그인 세션을 사용하려면 NEX_DIVE_BROWSER_PROFILE에 전용 프로필 폴더를 지정해야 해.')
        if persistent:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=profile_dir, headless=True, accept_downloads=False,
                service_workers='block', viewport={'width': 1365, 'height': 900})
        else:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(
                java_script_enabled=True,
                accept_downloads=False,
                service_workers="block",
                viewport={"width": 1365, "height": 900},
            )
            page = context.new_page()
            page.set_default_navigation_timeout(min(max_seconds * 1000, 15000))
            page.set_default_timeout(4000)

            def guard_request(route):
                try:
                    _validate_url(route.request.url)
                    if route.request.resource_type in {"image", "media", "font"}:
                        route.abort()
                    else:
                        route.continue_()
                except (ValueError, OSError):
                    route.abort()

            page.route("**/*", guard_request)
            try:
                page.goto(url, wait_until="domcontentloaded")
            except PlaywrightTimeoutError:
                pass
            final_url = page.url
            _validate_url(final_url)
            page.wait_for_timeout(900)
            previous_height = -1
            previous_length = -1
            stable_rounds = 0
            scroll_rounds = 0
            for _ in range(max_scroll_rounds):
                if time.monotonic() - started >= max_seconds:
                    break
                metrics = page.evaluate("""() => {
                    const nodes = [document.scrollingElement, ...document.querySelectorAll('*')];
                    const scrollable = nodes.filter(el => el && el.scrollHeight > el.clientHeight + 80)
                      .sort((a, b) => (b.scrollHeight - b.clientHeight) - (a.scrollHeight - a.clientHeight))[0];
                    return {
                      height: Math.max(document.body?.scrollHeight || 0, document.documentElement?.scrollHeight || 0,
                        scrollable?.scrollHeight || 0),
                      textLength: (document.body?.innerText || '').length,
                      scrollTop: scrollable?.scrollTop || 0
                    };
                }""")
                height = int(metrics.get("height", 0))
                length = int(metrics.get("textLength", 0))
                if height == previous_height and length == previous_length:
                    stable_rounds += 1
                else:
                    stable_rounds = 0
                if stable_rounds >= 2:
                    break
                previous_height, previous_length = height, length
                page.evaluate("""() => {
                    const nodes = [document.scrollingElement, ...document.querySelectorAll('*')];
                    const scrollable = nodes.filter(el => el && el.scrollHeight > el.clientHeight + 80)
                      .sort((a, b) => (b.scrollHeight - b.clientHeight) - (a.scrollHeight - a.clientHeight))[0];
                    if (scrollable) scrollable.scrollTo(0, scrollable.scrollHeight);
                    else window.scrollTo(0, Math.max(document.body.scrollHeight, document.documentElement.scrollHeight));
                }""")
                page.wait_for_timeout(650)
                scroll_rounds += 1

            title, body_text = _extract_rendered_content(page)
            text = "\\n".join(line.strip() for line in body_text.splitlines() if line.strip())
            if not text.strip():
                raise RuntimeError("브라우저 렌더링 후에도 읽을 수 있는 본문이 없어.")
            links = page.evaluate("""() => Array.from(document.querySelectorAll('a[href]')).map(a => a.href).slice(0, 100)""")
            return {
                "ok": True, "url": final_url, "title": title,
                "text": text[:MAX_TEXT], "truncated": len(text) > MAX_TEXT,
                "characters": min(len(text), MAX_TEXT), "reader": "playwright-rendered-dom",
                "scrollRounds": scroll_rounds, "links": links,
            }
        finally:
            context.close()
            if browser:
                browser.close()


def read_webpage(url: str, timeout: int = 45) -> dict:
    """Read visible text from a public HTML page; never execute page scripts."""
    _validate_url(url)
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; NEXDIVE-Reader/1.0)",
        "Accept": "text/html,application/xhtml+xml;q=0.9",
    })
    opener = build_opener(_SafeRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            final_url = response.geturl()
            _validate_url(final_url)
            content_type = response.headers.get_content_type()
            if content_type not in {"text/html", "application/xhtml+xml"}:
                raise ValueError("현재 웹페이지 읽기는 HTML 문서만 지원해.")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raw = raw[:MAX_BYTES]
            charset = response.headers.get_content_charset() or "utf-8"
    except HTTPError as exc:
        raise RuntimeError(f"웹페이지가 HTTP {exc.code}을 반환했어.") from exc
    except (URLError, OSError, TimeoutError) as exc:
        raise RuntimeError("웹페이지에 연결하지 못했어.") from exc
    try:
        html = raw.decode(charset, errors="replace")
    except LookupError:
        html = raw.decode("utf-8", errors="replace")
    parser = _TextExtractor()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    title = " ".join(parser.title_parts).strip()[:300]
    # When the optional browser is installed, use it for every page so lazy-loaded
    # and infinite-scroll sections are not missed just because the first HTML is long.
    needs_render = True
    if needs_render:
        try:
            return _read_with_browser(final_url, timeout=min(timeout + 8, 25))
        except Exception as exc:
            if not text:
                raise RuntimeError(f"브라우저로 페이지를 읽지 못했어: {type(exc).__name__}") from exc
    if not text:
        raise RuntimeError("읽을 수 있는 본문 텍스트가 없어. 로그인이나 JavaScript 렌더링이 필요한 페이지일 수 있어.")
    return {
        "ok": True, "url": final_url, "title": title,
        "text": text[:MAX_TEXT],
        "truncated": len(text) > MAX_TEXT or len(raw) >= MAX_BYTES,
        "characters": min(len(text), MAX_TEXT),
        "reader": "stdlib-html-text", "scrollRounds": 0,
        "links": [urljoin(final_url, link) for link in parser.links[:100]],
    }


def read_site_pages(url: str, max_pages: int = 6, timeout: int = 45) -> dict:
    """Read a bounded set of same-origin pages discovered from the starting page."""
    start = _validate_url(url)
    origin = (urlsplit(start).scheme, urlsplit(start).hostname, urlsplit(start).port)
    limit = max(1, min(int(max_pages), 8))
    queue, seen, pages = [start], set(), []
    while queue and len(pages) < limit:
        current = queue.pop(0)
        if current in seen:
            continue
        seen.add(current)
        try:
            result = read_webpage(current, timeout=timeout)
        except (RuntimeError, ValueError) as exc:
            pages.append({"url": current, "ok": False, "error": str(exc)[:240]})
            continue
        pages.append({key: value for key, value in result.items() if key != "links"})
        for link in result.get("links", []):
            try:
                candidate = _validate_url(urljoin(current, link))
                parsed = urlsplit(candidate)
                if (parsed.scheme, parsed.hostname, parsed.port) == origin and candidate not in seen and candidate not in queue:
                    queue.append(candidate)
            except (ValueError, OSError):
                continue
    return {"ok": True, "startUrl": start, "pagesRead": sum(1 for item in pages if item.get("ok", True)),
            "pageCount": len(pages), "pages": pages, "bounded": True}
