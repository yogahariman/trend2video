from typing import Any

import httpx


class ApiTrendSource:
    """Base for platform collectors requiring credentials."""

    name = "api"
    env_key = ""

    def __init__(self, api_key: str = "") -> None:
        self.api_key = api_key

    def collect(self) -> list[dict[str, Any]]:
        if not self.api_key:
            raise RuntimeError(
                f"{self.name} source requires {self.env_key}. "
                "Use --source manual meanwhile, or configure the API key in .env."
            )
        raise NotImplementedError(f"{self.name} API collector is not implemented yet")


class YouTubeTrendSource(ApiTrendSource):
    name = "youtube"
    env_key = "YOUTUBE_API_KEY"

    def __init__(self, api_key: str = "", query: str = "affiliate products", region_code: str = "ID", max_results: int = 25) -> None:
        super().__init__(api_key)
        self.query = query
        self.region_code = region_code
        self.max_results = max(1, min(max_results, 50))

    def collect(self) -> list[dict[str, Any]]:
        if not self.api_key:
            return super().collect()
        response = httpx.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet", "q": self.query, "type": "video",
                "order": "viewCount", "regionCode": self.region_code,
                "maxResults": self.max_results, "key": self.api_key,
            },
            timeout=30,
        )
        if response.is_error:
            raise RuntimeError(f"YouTube API HTTP {response.status_code}: {response.text[:500]}")
        payload = response.json()
        return [
            {
                "topic": item.get("snippet", {}).get("title", ""),
                "context": item.get("snippet", {}).get("description", ""),
                "source": "youtube",
                "evidence_url": f"https://www.youtube.com/watch?v={item.get('id', {}).get('videoId', '')}",
            }
            for item in payload.get("items", [])
        ]


class TikTokTrendSource(ApiTrendSource):
    name = "tiktok"
    env_key = "TIKTOK_API_KEY"


class ShopeeTrendSource(ApiTrendSource):
    name = "shopee"
    env_key = "SHOPEE_API_KEY"


def source_for(name: str, settings):
    from .google_trends import GoogleTrendsSource
    sources = {
        "google-trends": GoogleTrendsSource(settings.google_trends_geo, settings.google_trends_max_results, settings.google_trends_feed_url),
        "youtube": YouTubeTrendSource(settings.youtube_api_key, settings.youtube_trend_query, settings.youtube_region_code, settings.youtube_max_results),
        "tiktok": TikTokTrendSource(settings.tiktok_api_key),
        "shopee": ShopeeTrendSource(settings.shopee_api_key),
    }
    if name not in sources:
        raise ValueError(f"Unknown remote source: {name}")
    return sources[name]
