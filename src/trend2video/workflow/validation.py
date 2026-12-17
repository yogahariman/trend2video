from typing import Any


def validate_video_readiness(job: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    if job.get("state") != "SCRIPT_APPROVED":
        issues.append(f"Job state must be SCRIPT_APPROVED, got {job.get('state')!r}")
    if not job.get("trend"):
        issues.append("Trend is missing")
    if not job.get("product"):
        issues.append("Product is missing")
    if not job.get("product_facts"):
        issues.append("Product facts are missing")
    if not job.get("script"):
        issues.append("Script is missing")
    if job.get("mode") == "affiliate_review" and not job.get("disclosure"):
        issues.append("Affiliate disclosure is missing")
    validation = job.get("validation", {})
    if validation.get("valid") is False:
        issues.append("Claim validation requires review")
    return {"ready": not issues, "issues": issues}
