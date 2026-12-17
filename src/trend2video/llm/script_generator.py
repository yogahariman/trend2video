import json
import re
from typing import Any

from .providers import OpenRouterProvider
from .modes import MODES
from .claim_validator import validate_script


SYSTEM_PROMPT = """You write concise Indonesian affiliate product review scripts.
Use only the facts provided by the user. Never claim personal experience.
Do not invent specifications, discounts, health claims, or performance numbers.
Return valid JSON only, with no markdown fences and no extra commentary."""


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ValueError(f"Model did not return valid JSON: {text[:500]}") from exc
        try:
            value, _ = json.JSONDecoder().raw_decode(cleaned[start:])
        except json.JSONDecodeError:
            value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("Script response must be a JSON object")
    return value


def generate_script(
    provider: OpenRouterProvider,
    *,
    trend: str,
    product: str,
    price: str = "",
    commission: str = "",
    product_facts: str = "",
    audience: str = "pengguna TikTok Indonesia",
    duration_seconds: int = 20,
    mode: str = "affiliate_review",
    model: str,
) -> dict[str, Any]:
    if mode not in MODES:
        raise ValueError(f"Unknown mode: {mode}. Available: {', '.join(MODES)}")
    mode_config = MODES[mode]
    prompt = f"""Create one {duration_seconds}-second short-form video script.

Trend: {trend}
Product: {product}
Price: {price or 'not provided'}
Commission: {commission or 'not provided'}
Product facts: {product_facts or 'not provided'}
Audience: {audience}
Target duration: {duration_seconds} seconds
Content mode: {mode}
Mode description: {mode_config['description']}
Mode rules: {mode_config['rules']}
CTA guidance: {mode_config['cta']}
Disclosure guidance: {mode_config['disclosure'] or 'No affiliate disclosure is required.'}

Keep the spoken script under 120 words and use no more than 5 scenes.
Return exactly this JSON shape:
{{
  "hook": "short opening line",
  "angle": "review angle",
  "script": "spoken Indonesian narration",
  "scenes": [
    {{"duration": 5, "visual": "what to show", "text": "onscreen text"}}
  ],
  "caption": "short caption",
  "cta": "soft call to action",
  "disclosure": "disclosure text or empty string"
}}"""
    response = provider.complete(
        model=model,
        system=SYSTEM_PROMPT,
        prompt=prompt,
        temperature=0.5,
        max_tokens=2000,
    )
    result = _extract_json(response)
    result["mode"] = mode
    result["validation"] = validate_script(result, product_facts)
    return result
