#!/usr/bin/env python3
"""Check a bounded set of official academy sources using only the standard library."""
from __future__ import annotations

import json
import re
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent
CACHE_PATH = ROOT / "data" / "latest_updates_cache.json"
MAX_SOURCES = 4
MAX_RESPONSE_BYTES = 256 * 1024
ACADEMY_NAME = "Data Structures Visual Learning"
SOURCES = [
    {
        "name": "C++ Working Group status",
        "url": "https://isocpp.org/std/status",
        "kind": "documentation",
        "why_it_matters": "Language rule changes can affect the C++ examples, complexity reasoning, and portability assumptions.",
        "learn_next": "Review active language issues, then revisit memory, iteration, and container invariants.",
    },
    {
        "name": "Python collections documentation",
        "url": "https://docs.python.org/3/library/collections.html",
        "kind": "documentation",
        "why_it_matters": "Collection container behavior and APIs provide useful comparisons with the visualized structures.",
        "learn_next": "Compare deque, defaultdict, Counter, and namedtuple behavior with the local models.",
    },
    {
        "name": "Java utility collections API",
        "url": "https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html",
        "kind": "documentation",
        "why_it_matters": "Java collection interfaces and implementations provide a production comparison for the same structural ideas.",
        "learn_next": "Compare ArrayList, LinkedList, HashMap, and Deque contracts with local complexity notes.",
    },
]


class _PageMetadata(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: list[str] = []
        self.description = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "title":
            self.in_title = True
        if tag.lower() == "meta" and attributes.get("name", "").lower() == "description":
            self.description = attributes.get("content", "").strip()

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)


def _checked_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _clean(value: Any, limit: int = 600) -> str:
    if not isinstance(value, str):
        return ""
    text = re.sub(r"\s+", " ", value).strip()
    return text[:limit].rstrip()


def _load_cache(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(path: Path, payload: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".new")
        temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(path)
    except OSError:
        pass


def _fetch(
    source: dict[str, str],
    opener: Callable[..., Any],
    timeout: float,
) -> dict[str, Any]:
    request = urllib.request.Request(
        source["url"],
        headers={
            "Accept": "application/vnd.github+json, text/html;q=0.9, application/json;q=0.8",
            "User-Agent": "LearningAcademy-LatestUpdates/1.0",
        },
    )
    with opener(request, timeout=timeout) as response:
        content_type = str(response.headers.get("Content-Type", "")).lower()
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("source response exceeded the bounded read limit")
        text = body.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        result: dict[str, Any] = {
            "name": source["name"],
            "url": source["url"],
            "kind": source["kind"],
            "status": "online",
            "checked_at": _checked_at(),
            "http_status": getattr(response, "status", 200),
            "content_type": content_type,
            "last_modified": response.headers.get("Last-Modified"),
            "etag": response.headers.get("ETag"),
            "what_changed": "No verified version or feature change is stated in the source metadata.",
            "latest_release": None,
            "release_url": None,
            "why_it_matters": source["why_it_matters"],
            "learn_next": source["learn_next"],
        }
        if source["kind"] == "github_release":
            release = json.loads(text)
            if not isinstance(release, dict):
                raise ValueError("release source returned an unexpected shape")
            tag = _clean(release.get("tag_name"), 80)
            name = _clean(release.get("name"), 160)
            result.update({
                "latest_release": tag or name or "Version not supplied",
                "release_url": _clean(release.get("html_url"), 500) or source["url"],
                "published_at": _clean(release.get("published_at"), 80) or None,
                "what_changed": _clean(release.get("body"), 600)
                or "The source reports this release but supplied no release-note summary.",
            })
        else:
            parser = _PageMetadata()
            parser.feed(text)
            title = _clean(" ".join(parser.title_parts), 180)
            description = _clean(parser.description, 600)
            result["document_title"] = title or source["name"]
            result["source_summary"] = description or (
                "The official page was reachable; it did not expose a description in page metadata."
            )
        return result


def check_latest_updates(
    *,
    cache_path: Path = CACHE_PATH,
    opener: Callable[..., Any] = urllib.request.urlopen,
    timeout: float = 3.0,
    now: str | None = None,
) -> dict[str, Any]:
    attempt_time = now or _checked_at()
    cache = _load_cache(cache_path)
    cached_by_url = cache.get("sources", {}) if isinstance(cache.get("sources"), dict) else {}
    results: list[dict[str, Any]] = []
    online_results: list[dict[str, Any]] = []
    for source in SOURCES[:MAX_SOURCES]:
        try:
            result = _fetch(source, opener, timeout)
            online_results.append(result)
        except (
            OSError, urllib.error.URLError, socket.timeout, TimeoutError,
            ValueError, json.JSONDecodeError,
        ) as exc:
            cached = cached_by_url.get(source["url"])
            if isinstance(cached, dict):
                result = {
                    **cached,
                    "status": "fallback-cache",
                    "checked_at": attempt_time,
                    "cached_checked_at": cached.get("checked_at"),
                    "error": f"{type(exc).__name__}: {_clean(str(exc), 180)}",
                }
            else:
                result = {
                    "name": source["name"],
                    "url": source["url"],
                    "kind": source["kind"],
                    "status": "fallback-local",
                    "checked_at": attempt_time,
                    "what_changed": "No online or cached metadata is available; no latest release or feature is inferred.",
                    "latest_release": None,
                    "why_it_matters": source["why_it_matters"],
                    "learn_next": source["learn_next"],
                    "error": f"{type(exc).__name__}: {_clean(str(exc), 180)}",
                }
        results.append(result)
    if online_results:
        new_cache = {
            "checked_at": attempt_time,
            "academy": ACADEMY_NAME,
            "sources": {
                result["url"]: result
                for result in online_results
            },
        }
        for url, cached in cached_by_url.items():
            new_cache["sources"].setdefault(url, cached)
        _save_cache(cache_path, new_cache)
    online_count = sum(result["status"] == "online" for result in results)
    status = "online" if online_count == len(results) else (
        "mixed" if online_count else "fallback"
    )
    return {
        "academy": ACADEMY_NAME,
        "checked_at": attempt_time,
        "status": status,
        "online": online_count > 0,
        "source_limit": MAX_SOURCES,
        "sources": results,
        "limitation": (
            "Only verified HTTP/page metadata or official release JSON is shown. "
            "A reachable documentation page is not treated as proof of a new release or feature."
        ),
    }


def format_latest_updates(payload: dict[str, Any]) -> str:
    lines = [
        f"Latest Updates - {payload['academy']}",
        f"Checked at: {payload['checked_at']}  |  Status: {payload['status'].upper()}",
        "",
    ]
    for source in payload["sources"]:
        lines.append(f"[{source['status'].upper()}] {source['name']}")
        if source.get("latest_release"):
            lines.append(f"Latest release: {source['latest_release']}")
        if source.get("published_at"):
            lines.append(f"Published: {source['published_at']}")
        if source.get("document_title"):
            lines.append(f"Official page: {source['document_title']}")
        lines.append(f"What changed: {source['what_changed']}")
        lines.append(f"Why it matters: {source['why_it_matters']}")
        lines.append(f"Learn next: {source['learn_next']}")
        lines.append(f"URL: {source['url']}")
        if source.get("release_url") and source["release_url"] != source["url"]:
            lines.append(f"Release notes: {source['release_url']}")
        lines.append("")
    lines.append(payload["limitation"])
    return "\n".join(lines)
