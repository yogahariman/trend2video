import json
import re
from pathlib import Path
from typing import Any

from ..llm.providers import OpenRouterProvider


def _parse_json(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        if start < 0:
            raise ValueError(f"Trend analyzer did not return JSON: {cleaned[:500]}")
        try:
            value, _ = json.JSONDecoder().raw_decode(cleaned[start:])
        except json.JSONDecodeError as exc:
            end = cleaned.rfind("}")
            if end <= start:
                raise ValueError(f"Trend analyzer did not return valid JSON: {cleaned[:500]}") from exc
            value = json.loads(cleaned[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("Trend analysis must be a JSON object")
    return value


def analyze_trend(provider: OpenRouterProvider, trend: str, context: str, model: str, categories: list[str] | None = None) -> dict[str, Any]:
    category_list = ", ".join(categories or [])
    response = provider.complete(
        model=model,
        system=(
            "You are an Indonesian content trend analyst. Return valid JSON only. "
            "Do not claim that a trend is objectively viral unless evidence is supplied. "
            "Treat the input as a hypothesis and clearly separate assumptions from facts."
        ),
        prompt=f"""Analyze this potential content trend for an affiliate video workflow.

Trend hypothesis: {trend}
Evidence or context: {context or 'No evidence supplied'}
Available categories: {category_list or 'infer a suitable category'}

Keep every string concise, use at most 5 items per list, and keep evidence_note under 40 words.

Return exactly this JSON shape:
{{
  "topic": "normalized topic",
  "audience": "target audience",
  "format": "recommended short-video format",
  "pain_points": ["pain point 1"],
  "keywords": ["keyword 1"],
  "product_categories": ["relevant product category"],
  "category": "one best category from the available categories, or other",
  "trend_score": 0,
  "confidence": "low, medium, or high",
  "recommended_angles": ["angle 1"],
  "evidence_note": "what is known versus assumed"
}}""",
        # Keep batch analysis compact enough for free-model output limits.
        temperature=0.2,
        max_tokens=1600,
    )
    result = _parse_json(response)
    result["input_trend"] = trend
    return result

def filter_trend(provider: OpenRouterProvider, trend: str, context: str, model: str, categories: list[str]) -> dict[str, Any]:
    response = provider.complete(
        model=model,
        system="You are a strict relevance filter for an Indonesian affiliate content workflow. Return valid JSON only.",
        prompt=f"Decide whether this trend can lead to an affiliate product video. Trend: {trend}. Context: {context or 'No context'}. Allowed categories: {', '.join(categories)}. Reject news, politics, sports, celebrities, accidents, and topics with no plausible product angle. Return exactly JSON with relevant (boolean), category (allowed category or other), and reason (brief).",
        temperature=0,
        max_tokens=300,
    )
    result = _parse_json(response)
    result["input_trend"] = trend
    return result
