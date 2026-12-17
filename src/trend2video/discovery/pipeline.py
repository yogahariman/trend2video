import json
from pathlib import Path
from typing import Any


def collect_local(source: str, input_file: str | None = None) -> list[dict[str, Any]]:
    path = Path(input_file) if input_file else Path("data/trends/sources") / f"{source}.json"
    if not path.exists():
        raise FileNotFoundError(f"Trend source file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("trends", [])
    return payload


def rank_trends(items: list[dict[str, Any]], top: int, category: str | None = None) -> list[dict[str, Any]]:
    if category and category.lower() != "all":
        wanted = category.casefold()
        items = [item for item in items if wanted in str(
            item.get("category", item.get("analysis", item).get("category", ""))
        ).casefold() or any(wanted in str(value).casefold() for value in item.get(
            "product_categories", item.get("analysis", item).get("product_categories", [])
        ))]
    def score(item: dict[str, Any]) -> float:
        analysis = item.get("analysis", item)
        trend_score = float(analysis.get("trend_score", 0) or 0)
        confidence = {"high": 100, "medium": 70, "low": 40}.get(
            str(analysis.get("confidence", "low")).lower(), 40
        )
        product_fit = min(100, len(analysis.get("product_categories", [])) * 12)
        return round(trend_score * 0.6 + confidence * 0.2 + product_fit * 0.2, 2)

    ranked = []
    for index, item in enumerate(items, start=1):
        result = dict(item)
        result["rank_score"] = score(item)
        ranked.append(result)
    ranked.sort(key=lambda item: item["rank_score"], reverse=True)
    for index, item in enumerate(ranked[:top], start=1):
        item["rank"] = index
    return ranked[:top]
