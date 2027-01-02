"""Deterministic provenance and evidence-quality checks for web research.

These checks describe observable source properties; they do not claim that a
domain or page is factually trustworthy. Model-generated conclusions must retain
uncertainty and cite the supporting source IDs.
"""
from __future__ import annotations

from collections import Counter
from ipaddress import ip_address
from urllib.parse import urlsplit

MAX_URL = 1200
AGGREGATOR_HOSTS = {
    "www.bing.com", "bing.com", "www.google.com", "google.com",
    "search.yahoo.com", "duckduckgo.com",
}


def inspect_sources(sources: list[dict]) -> dict:
    if not isinstance(sources, list):
        raise ValueError("출처 목록은 배열이어야 해.")

    inspected = []
    host_counts: Counter[str] = Counter()
    seen_urls: set[str] = set()

    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            continue
        raw_url = source.get("url", "")
        url = raw_url.strip() if isinstance(raw_url, str) else ""
        parsed = urlsplit(url)
        scheme = parsed.scheme.lower()
        host = (parsed.hostname or "").lower().rstrip(".")
        flags: list[str] = []

        valid_url = (
            len(url) <= MAX_URL
            and scheme in {"http", "https"}
            and bool(host)
            and not parsed.username
            and not parsed.password
        )
        if not valid_url:
            flags.append("invalid_or_unsupported_url")
        if valid_url and scheme != "https":
            flags.append("not_https")
        if host in AGGREGATOR_HOSTS:
            flags.append("search_or_aggregator_page")
        if host:
            try:
                ip_address(host)
                flags.append("ip_address_host")
            except ValueError:
                pass

        duplicate = url in seen_urls if url else False
        if url:
            seen_urls.add(url)
        if duplicate:
            flags.append("duplicate_url")
        if host:
            host_counts[host] += 1

        title = source.get("pageTitle") or source.get("title") or ""
        body = source.get("pageText") or ""
        snippet = source.get("snippet") or ""
        body_text = body if isinstance(body, str) else ""
        snippet_text = snippet if isinstance(snippet, str) else ""
        page_read = source.get("pageRead") == "full-html-text" and bool(body_text.strip())
        if not isinstance(title, str) or not title.strip():
            flags.append("missing_title")
        if not page_read:
            flags.append("not_full_page_read")
        if len(body_text.strip()) < 200:
            flags.append("limited_page_text")
        if not page_read and len(snippet_text.strip()) < 40:
            flags.append("weak_excerpt")

        inspected.append({
            "sourceId": index,
            "host": host or None,
            "https": scheme == "https",
            "pageRead": page_read,
            "duplicate": duplicate,
            "flags": flags,
            "evidenceLength": len(body_text.strip()),
            "titlePresent": isinstance(title, str) and bool(title.strip()),
        })

    unique_hosts = len(host_counts)
    total = len(inspected)
    return {
        "method": "observable-provenance-checks-v1",
        "totalSources": total,
        "uniqueHosts": unique_hosts,
        "hostCounts": dict(host_counts),
        "sources": inspected,
        "limitations": [
            "HTTPS confirms transport encryption, not factual accuracy.",
            "A domain reputation score is not inferred from its name.",
            "Claims still require direct comparison with cited page text and independent sources.",
        ],
    }
