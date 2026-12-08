from __future__ import annotations

import json
import sys
import urllib.error
import unittest
from email.message import Message
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import latest_updates


class _Response:
    status = 200

    def __init__(self, body: bytes, content_type: str) -> None:
        self.body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.headers["Last-Modified"] = "Tue, 08 Dec 2026 00:00:00 GMT"

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self.body[:size]


def _offline(*args: object, **kwargs: object) -> object:
    raise urllib.error.URLError("TLS unavailable")


def test_latest_updates_uses_bounded_official_sources_and_local_fallback() -> None:
    assert 0 < len(latest_updates.SOURCES) <= latest_updates.MAX_SOURCES
    assert all(source["url"].startswith("https://") for source in latest_updates.SOURCES)
    cache_path = ROOT / "data" / ".test_latest_updates_cache.json"
    try:
        result = latest_updates.check_latest_updates(
            cache_path=cache_path,
            opener=_offline,
            now="2026-12-08T11:42:00Z",
        )
        assert result["checked_at"] == "2026-12-08T11:42:00Z"
        assert result["status"] == "fallback"
        assert result["online"] is False
        assert all(item["status"] == "fallback-local" for item in result["sources"])
        assert all(item["latest_release"] is None for item in result["sources"])
        assert "no latest release" in latest_updates.format_latest_updates(result).lower()
    finally:
        cache_path.unlink(missing_ok=True)


def test_latest_updates_reuses_only_cached_source_data_after_failure() -> None:
    cache_path = ROOT / "data" / ".test_latest_updates_cache.json"
    source = latest_updates.SOURCES[0]
    cached = {
        **source,
        "status": "online",
        "checked_at": "2026-12-07T10:00:00Z",
        "what_changed": "Cached official page metadata.",
        "latest_release": None,
    }
    cache_path.write_text(json.dumps({"sources": {source["url"]: cached}}), encoding="utf-8")
    try:
        result = latest_updates.check_latest_updates(cache_path=cache_path, opener=_offline)
        item = next(item for item in result["sources"] if item["url"] == source["url"])
        assert item["status"] == "fallback-cache"
        assert item["cached_checked_at"] == "2026-12-07T10:00:00Z"
        assert item["what_changed"] == "Cached official page metadata."
    finally:
        cache_path.unlink(missing_ok=True)


def test_latest_updates_reports_only_source_supplied_release_metadata() -> None:
    def online(request: object, timeout: float) -> _Response:
        url = request.full_url  # type: ignore[attr-defined]
        if "api.github.com" in url:
            return _Response(json.dumps({
                "tag_name": "v9.8.7",
                "name": "Official release",
                "published_at": "2026-12-01T00:00:00Z",
                "html_url": "https://github.example/official/release",
                "body": "Verified release-note text.",
            }).encode(), "application/json")
        return _Response(
            b"<html><head><title>Official docs</title>"
            b'<meta name="description" content="Verified page metadata.">'
            b"</head></html>",
            "text/html; charset=utf-8",
        )

    cache_path = ROOT / "data" / ".test_latest_updates_cache.json"
    try:
        result = latest_updates.check_latest_updates(cache_path=cache_path, opener=online)
        assert result["online"] is True
        assert all(item["status"] == "online" for item in result["sources"])
        releases = [item for item in result["sources"] if item["latest_release"]]
        for release in releases:
            assert release["latest_release"] == "v9.8.7"
            assert release["what_changed"] == "Verified release-note text."
    finally:
        cache_path.unlink(missing_ok=True)


class LatestUpdatesTests(unittest.TestCase):
    def test_local_fallback(self) -> None:
        test_latest_updates_uses_bounded_official_sources_and_local_fallback()

    def test_cached_fallback(self) -> None:
        test_latest_updates_reuses_only_cached_source_data_after_failure()

    def test_verified_online_metadata(self) -> None:
        test_latest_updates_reports_only_source_supplied_release_metadata()
