import re
from typing import Any


RISKY_PATTERNS = {
    "personal_experience": r"\b(saya sudah mencoba|saya pakai|setelah saya gunakan|pengalaman saya)\b",
    "absolute_claim": r"\b(terbaik|paling bagus|nomor satu|100%|pasti berhasil|tanpa risiko)\b",
    "medical_claim": r"\b(menyembuhkan|mengobati|mencegah penyakit|aman untuk semua)\b",
}


def validate_script(script: dict[str, Any], product_facts: str = "") -> dict[str, Any]:
    text_parts = [str(script.get("hook", "")), str(script.get("script", ""))]
    text_parts.extend(str(scene.get("text", "")) for scene in script.get("scenes", []))
    text = " ".join(text_parts)
    issues: list[str] = []
    categories: list[str] = []

    for category, pattern in RISKY_PATTERNS.items():
        if re.search(pattern, text, flags=re.IGNORECASE):
            categories.append(category)
            issues.append(f"Script contains a risky {category} claim")

    supplied_facts = product_facts.lower()
    for phrase in ("tanpa lem", "kabel tipis", "tahan lama", "waterproof", "anti air"):
        if phrase in text.lower() and phrase not in supplied_facts:
            categories.append("unsupported_claim")
            issues.append(f"Claim '{phrase}' is not present in product-facts")

    if not script.get("disclosure"):
        issues.append("Affiliate disclosure is missing or empty")
        categories.append("missing_disclosure")

    return {
        "valid": not issues,
        "issues": issues,
        "categories": sorted(set(categories)),
        "action": "approve_or_review" if not issues else "review_or_regenerate",
    }
