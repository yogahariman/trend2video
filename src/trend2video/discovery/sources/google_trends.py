from typing import Any
from xml.etree import ElementTree

import httpx


class GoogleTrendsSource:
    """Collect Google's current Trending Now RSS feed; no API key is needed."""

    name = "google-trends"

    def __init__(self, geo: str = "ID", max_results: int = 25, feed_url: str = "https://trends.google.com/trending/rss") -> None:
        self.geo = geo.upper()
        self.max_results = max(1, min(max_results, 100))
        self.feed_url = feed_url

    @staticmethod
    def _text(parent: ElementTree.Element, tag: str) -> str:
        node = parent.find(tag)
        return (node.text or "").strip() if node is not None else ""

    @classmethod
    def parse_feed(cls, xml: str, max_results: int = 25) -> list[dict[str, Any]]:
        root = ElementTree.fromstring(xml)
        records: list[dict[str, Any]] = []
        for item in root.findall(".//item")[:max_results]:
            title = cls._text(item, "title")
            if not title:
                continue
            records.append({
                "topic": title,
                "context": cls._text(item, "description"),
                "source": "google-trends",
                "evidence_url": cls._text(item, "link"),
                "published_at": cls._text(item, "pubDate"),
            })
        return records

    def collect(self) -> list[dict[str, Any]]:
        response = httpx.get(self.feed_url, params={"geo": self.geo}, timeout=30, follow_redirects=True)
        if response.is_error:
            raise RuntimeError(f"Google Trends feed HTTP {response.status_code}: {response.text[:300]}")
        try:
            return self.parse_feed(response.text, self.max_results)
        except ElementTree.ParseError as exc:
            raise RuntimeError("Google Trends returned invalid RSS/XML data") from exc
