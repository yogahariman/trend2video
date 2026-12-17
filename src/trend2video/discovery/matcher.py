import json
import re
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from .schema import AffiliateProduct


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", value.lower()) if len(token) > 2}


def discover_opportunities(trend: str, products: list[dict], trend_analysis: dict | None = None) -> list[dict]:
    trend_analysis = trend_analysis or {}
    analysis_terms = " ".join([
        str(trend_analysis.get("topic", "")),
        " ".join(trend_analysis.get("keywords", [])),
        " ".join(trend_analysis.get("pain_points", [])),
        " ".join(trend_analysis.get("product_categories", [])),
    ])
    trend_tokens = _tokens(f"{trend} {analysis_terms}")
    results = []
    for product in products:
        searchable = " ".join([
            str(product.get("name", "")),
            str(product.get("category", "")),
            str(product.get("facts", "")),
            " ".join(product.get("keywords", [])),
        ])
        overlap = len(trend_tokens & _tokens(searchable))
        relevance = min(100, overlap / max(1, len(trend_tokens)) * 100)
        rating = float(product.get("rating", 0) or 0)
        rating_score = min(100, rating / 5 * 100)
        commission = float(product.get("commission_rate", 0) or 0)
        commission_score = min(100, commission * 5)
        sold = float(product.get("sold_count", 0) or 0)
        sales_score = min(100, sold / 1000 * 100)
        visual_score = float(product.get("visual_potential", 50) or 50)
        score = round(
            relevance * 0.35
            + rating_score * 0.20
            + commission_score * 0.20
            + sales_score * 0.15
            + visual_score * 0.10,
            2,
        )
        results.append({
            "opportunity_id": f"opp_{uuid4().hex[:10]}",
            "trend": trend,
            "product": product,
            "scores": {
                "relevance": round(relevance, 2),
                "rating": round(rating_score, 2),
                "commission": round(commission_score, 2),
                "sales": round(sales_score, 2),
                "visual_potential": round(visual_score, 2),
                "total": score,
            },
            "recommended_angle": (
                (trend_analysis.get("recommended_angles") or [
                    f"{trend}: masalah yang dapat dibantu oleh {product.get('name', 'produk ini')}"
                ])[0]
            ),
            "state": "OPPORTUNITY_PENDING_APPROVAL",
        })
    return sorted(results, key=lambda item: item["scores"]["total"], reverse=True)


def load_products(path: str) -> list[dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("products", [])
    if not isinstance(payload, list):
        raise ValueError("Products file must contain a JSON list or {products: [...]} object")
    return payload


def validate_products(products: list[dict]) -> list[dict]:
    """Return structured warnings/errors without contacting any provider."""
    results = []
    for index, product in enumerate(products):
        issues = []
        try:
            AffiliateProduct.model_validate(product)
        except ValidationError as exc:
            issues.extend(error["msg"] for error in exc.errors())
        results.append({"index": index, "name": product.get("name", ""), "valid": not issues, "issues": issues})
    return results
