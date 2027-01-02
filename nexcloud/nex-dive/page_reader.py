"""Safe public-web HTML reader with bounded extraction and SSRF protections."""
from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError
import ipaddress
import socket

MAX_BYTES = 1_500_000
MAX_TEXT = 12_000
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
    def handle_starttag(self, tag, attrs):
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


def read_webpage(url: str, timeout: int = 12) -> dict:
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
    if not text:
        raise RuntimeError("읽을 수 있는 본문 텍스트가 없어. 로그인이나 JavaScript가 필요한 페이지일 수 있어.")
    return {
        "ok": True,
        "url": final_url,
        "title": " ".join(parser.title_parts).strip()[:300],
        "text": text[:MAX_TEXT],
        "truncated": len(text) > MAX_TEXT or len(raw) >= MAX_BYTES,
        "characters": min(len(text), MAX_TEXT),
        "reader": "stdlib-html-text",
    }
