from typer import Option, Typer
from typing import Optional
import json
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from .config import settings
from .llm.providers import OpenRouterProvider
from .llm.script_generator import generate_script
from .llm.modes import MODES
from .telegram.bot import TelegramBot
from .workflow.states import JobState
from .workflow.validation import validate_video_readiness
import shutil
from .rendering.mock import render_mock_video
from .discovery.matcher import discover_opportunities, load_products, validate_products
from .discovery.analyzer import analyze_trend, filter_trend
from .discovery.pipeline import collect_local, rank_trends
from .discovery.sources.remote import source_for

app = Typer(help="Trend-first affiliate video factory")

@app.command()
def status() -> None:
    """Show the current MVP status."""
    print("trend2video: scaffolding ready")
    print("Pipeline: trends -> products -> script -> video -> Telegram")

@app.command()
def states() -> None:
    """List the human approval states used by the workflow."""
    for state in JobState:
        print(state.value)

@app.command("test-llm")
def test_llm() -> None:
    """Send a minimal request to the configured OpenRouter model."""
    model = settings.openrouter_script_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    answer = provider.complete(
        model=model,
        system="You are a concise assistant for an affiliate video workflow.",
        prompt="Reply with exactly: OPENROUTER_OK",
        temperature=0,
        max_tokens=20,
    )
    print(f"model: {model}")
    print(answer.strip())

@app.command("test-telegram")
def test_telegram() -> None:
    """Send a Telegram approval test message."""
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    bot.send_approval(
        "trend2video Telegram test berhasil. Pilih aksi untuk menguji approval:",
        [[
            {"text": "✅ Approve", "callback_data": "test:approve"},
            {"text": "❌ Reject", "callback_data": "test:reject"},
        ]],
    )
    print("Telegram test message sent")

@app.command("send-script")
def send_script(script_file: Path = Option(..., "--file", exists=True, dir_okay=False)) -> None:
    """Send a generated script JSON to Telegram for approval."""
    payload = json.loads(script_file.read_text(encoding="utf-8"))
    job_id = payload.get("job_id", script_file.stem)
    validation = payload.get("validation", {})
    validation_text = "✅ valid" if validation.get("valid") else "⚠️ review required"
    text = (
        f"📝 Script siap direview\n\n"
        f"Job: {job_id}\n"
        f"Mode: {payload.get('mode', 'unknown')}\n"
        f"Hook: {payload.get('hook', '')}\n\n"
        f"Script:\n{payload.get('script', '')}\n\n"
        f"Validation: {validation_text}\n"
        f"CTA: {payload.get('cta', '')}\n"
        f"Disclosure: {payload.get('disclosure', '')}"
    )
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    bot.send_approval(text, [[
        {"text": "✅ Approve Script", "callback_data": f"script:{job_id}:approve"},
        {"text": "❌ Reject", "callback_data": f"script:{job_id}:reject"},
        {"text": "🔄 Regenerate", "callback_data": f"script:{job_id}:regenerate"},
    ]])
    print(f"Script sent for approval: {job_id}")

@app.command("wait-approval")
def wait_approval(
    job_id: str = Option(..., "--job-id"),
    timeout: int = Option(300, "--timeout", min=1),
) -> None:
    """Wait for a Telegram script approval callback."""
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    action = bot.wait_for_approval(job_id, timeout_seconds=timeout, kind="script")
    job_file = Path("data/jobs") / f"{job_id}.json"
    if not job_file.exists():
        raise FileNotFoundError(f"Job file not found: {job_file}")
    payload = json.loads(job_file.read_text(encoding="utf-8"))
    state_by_action = {
        "approve": "SCRIPT_APPROVED",
        "reject": "REJECTED",
        "regenerate": "SCRIPT_PENDING_APPROVAL",
    }
    payload["state"] = state_by_action[action]
    payload["approval_action"] = action
    payload["approved_by"] = "telegram"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    job_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"job={job_id} action={action}")
    print(f"state={payload['state']}")

@app.command("create-script-job")
def create_script_job(
    mode: str = Option("affiliate_review", "--mode"),
    trend: str = Option(..., "--trend"),
    product: str = Option(..., "--product"),
    price: str = Option("", "--price"),
    commission: str = Option("", "--commission"),
    product_facts: str = Option("", "--product-facts"),
    audience: str = Option("pengguna TikTok Indonesia", "--audience"),
    duration: int = Option(20, "--duration", min=10, max=60),
    send_telegram: bool = Option(False, "--send-telegram", help="Also send the script to Telegram."),
) -> None:
    """Generate, validate, persist, and send a script job to Telegram."""
    model = settings.openrouter_script_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    script = generate_script(
        provider,
        trend=trend,
        product=product,
        price=price,
        commission=commission,
        product_facts=product_facts,
        audience=audience,
        duration_seconds=duration,
        mode=mode,
        model=model,
    )
    job_id = f"job_{uuid4().hex[:10]}"
    payload = {
        "job_id": job_id,
        "state": "SCRIPT_PENDING_APPROVAL",
        "trend": trend,
        "product": product,
        "price": price,
        "commission": commission,
        "product_facts": product_facts,
        **script,
    }
    jobs_dir = Path("data/jobs")
    jobs_dir.mkdir(parents=True, exist_ok=True)
    job_file = jobs_dir / f"{job_id}.json"
    job_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    validation = payload.get("validation", {})
    validation_text = "✅ valid" if validation.get("valid") else "⚠️ review required"
    message = (
        f"📝 Script siap direview\n\nJob: {job_id}\n"
        f"Mode: {mode}\nHook: {payload.get('hook', '')}\n\n"
        f"Script:\n{payload.get('script', '')}\n\n"
        f"Validation: {validation_text}\nCTA: {payload.get('cta', '')}\n"
        f"Disclosure: {payload.get('disclosure', '')}"
    )
    if send_telegram:
        bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
        bot.send_approval(message, [[
            {"text": "✅ Approve Script", "callback_data": f"script:{job_id}:approve"},
            {"text": "❌ Reject", "callback_data": f"script:{job_id}:reject"},
            {"text": "🔄 Regenerate", "callback_data": f"script:{job_id}:regenerate"},
        ]])
    print(f"job_id={job_id}")
    print(f"saved={job_file}")
    print("state=SCRIPT_PENDING_APPROVAL")

@app.command("validate-job")
def validate_job(job_id: str = Option(..., "--job-id")) -> None:
    """Check whether an approved job is ready for video generation."""
    job_file = Path("data/jobs") / f"{job_id}.json"
    if not job_file.exists():
        raise FileNotFoundError(f"Job file not found: {job_file}")
    payload = json.loads(job_file.read_text(encoding="utf-8"))
    result = validate_video_readiness(payload)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["ready"]:
        raise SystemExit(1)

@app.command("check-video-tools")
def check_video_tools() -> None:
    """Check local tools required for final video rendering."""
    ffmpeg = shutil.which("ffmpeg")
    print(f"ffmpeg={ffmpeg or 'NOT_FOUND'}")

@app.command("generate-mock-video")
def generate_mock_video(job_id: str = Option(..., "--job-id")) -> None:
    """Render a free FFmpeg test video from an approved job."""
    job_file = Path("data/jobs") / f"{job_id}.json"
    if not job_file.exists():
        raise FileNotFoundError(f"Job file not found: {job_file}")
    payload = json.loads(job_file.read_text(encoding="utf-8"))
    readiness = validate_video_readiness(payload)
    if not readiness["ready"]:
        print(json.dumps(readiness, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    video_path = render_mock_video(payload)
    payload["video_provider"] = "mock_ffmpeg"
    payload["video_path"] = video_path
    payload["state"] = "VIDEO_PENDING_APPROVAL"
    job_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"video={video_path}")
    print("state=VIDEO_PENDING_APPROVAL")

@app.command("send-video")
def send_video(job_id: str = Option(..., "--job-id")) -> None:
    """Send the rendered job video to Telegram."""
    job_file = Path("data/jobs") / f"{job_id}.json"
    if not job_file.exists():
        raise FileNotFoundError(f"Job file not found: {job_file}")
    payload = json.loads(job_file.read_text(encoding="utf-8"))
    video_path = payload.get("video_path")
    if not video_path or not Path(video_path).exists():
        raise FileNotFoundError("Rendered video not found in job")
    caption = f"🎬 {payload.get('product', 'Video')}\n\n{payload.get('cta', '')}"
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    bot.send_video(video_path, caption)
    print(f"sent={video_path}")

@app.command("send-opportunity")
def send_opportunity(
    opportunity_file: Path = Option(..., "--file", exists=True, dir_okay=False),
    index: int = Option(0, "--index", min=0),
) -> None:
    """Send a ranked opportunity to Telegram for product approval."""
    payload = json.loads(opportunity_file.read_text(encoding="utf-8"))
    opportunities = payload if isinstance(payload, list) else [payload]
    if index >= len(opportunities):
        raise IndexError(f"Opportunity index {index} is out of range")
    opportunity = opportunities[index]
    opportunity_id = opportunity["opportunity_id"]
    product = opportunity.get("product", {})
    scores = opportunity.get("scores", {})
    text = (
        f"🔎 Affiliate opportunity\n\n"
        f"ID: {opportunity_id}\n"
        f"Trend: {opportunity.get('trend', '')}\n"
        f"Product: {product.get('name', '')}\n"
        f"Price: {product.get('price', '')}\n"
        f"Commission: {product.get('commission_rate', '')}%\n"
        f"Rating: {product.get('rating', '')}\n"
        f"Score: {scores.get('total', '')}\n"
        f"Recommended angle: {opportunity.get('recommended_angle', '')}\n\n"
        f"Facts: {product.get('facts', '')}"
    )
    output_file = Path("data/opportunities") / f"{opportunity_id}.json"
    opportunity["state"] = "OPPORTUNITY_PENDING_APPROVAL"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(opportunity, ensure_ascii=False, indent=2), encoding="utf-8")
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    bot.send_approval(text, [[
        {"text": "✅ Approve Product", "callback_data": f"opportunity:{opportunity_id}:approve"},
        {"text": "❌ Reject", "callback_data": f"opportunity:{opportunity_id}:reject"},
    ]])
    print(f"opportunity_id={opportunity_id}")
    print(f"saved={output_file}")

@app.command("filter-trends")
def filter_trends_command(input_file: Path = Option(..., "--input", exists=True, dir_okay=False)) -> None:
    """Use AI to keep only trends with a plausible affiliate category."""
    raw = json.loads(input_file.read_text(encoding="utf-8"))
    model = settings.openrouter_discovery_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    categories = [x.strip() for x in settings.trend_categories.split(",") if x.strip()]
    filtered = []
    for item in raw:
        decision = filter_trend(provider, item.get("topic", ""), item.get("context", ""), model, categories)
        if decision.get("relevant") is True and decision.get("category") != "other":
            kept = dict(item)
            kept["category"] = decision.get("category", "")
            kept["filter_reason"] = decision.get("reason", "")
            filtered.append(kept)
    output_dir = Path("data/trends/filtered")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{input_file.stem}.json"
    output_file.write_text(json.dumps(filtered, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(filtered, ensure_ascii=False, indent=2))
    print(f"kept={len(filtered)} saved={output_file}")

@app.command("wait-opportunity")
def wait_opportunity(
    opportunity_id: str = Option(..., "--opportunity-id"),
    timeout: int = Option(300, "--timeout", min=1),
) -> None:
    """Wait for Telegram product approval and update the opportunity file."""
    opportunity_file = Path("data/opportunities") / f"{opportunity_id}.json"
    if not opportunity_file.exists():
        raise FileNotFoundError(f"Opportunity file not found: {opportunity_file}")
    bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
    action = bot.wait_for_approval(opportunity_id, timeout_seconds=timeout, kind="opportunity")
    payload = json.loads(opportunity_file.read_text(encoding="utf-8"))
    payload["approval_action"] = action
    payload["state"] = "OPPORTUNITY_APPROVED" if action == "approve" else "OPPORTUNITY_REJECTED"
    opportunity_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"opportunity={opportunity_id} action={action} state={payload['state']}")

@app.command("create-script-from-opportunity")
def create_script_from_opportunity(
    opportunity_id: str = Option(..., "--opportunity-id"),
    duration: int = Option(20, "--duration", min=10, max=60),
    send_telegram: bool = Option(False, "--send-telegram", help="Also send the script to Telegram."),
) -> None:
    """Create and send a script job from an approved opportunity."""
    opportunity_file = Path("data/opportunities") / f"{opportunity_id}.json"
    if not opportunity_file.exists():
        raise FileNotFoundError(f"Opportunity file not found: {opportunity_file}")
    opportunity = json.loads(opportunity_file.read_text(encoding="utf-8"))
    if opportunity.get("state") != "OPPORTUNITY_APPROVED":
        raise ValueError(
            f"Opportunity must be OPPORTUNITY_APPROVED, got {opportunity.get('state')!r}"
        )
    product = opportunity.get("product", {})
    mode = "affiliate_review"
    model = settings.openrouter_script_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    script = generate_script(
        provider,
        trend=opportunity.get("trend", ""),
        product=product.get("name", ""),
        price=product.get("price", ""),
        commission=f"{product.get('commission_rate', '')}%",
        product_facts=product.get("facts", ""),
        audience=(opportunity.get("trend_analysis") or {}).get("audience", "pengguna TikTok Indonesia"),
        duration_seconds=duration,
        mode=mode,
        model=model,
    )
    job_id = f"job_{uuid4().hex[:10]}"
    payload = {
        "job_id": job_id,
        "state": "SCRIPT_PENDING_APPROVAL",
        "source_opportunity_id": opportunity_id,
        "trend": opportunity.get("trend", ""),
        "product": product.get("name", ""),
        "price": product.get("price", ""),
        "commission": product.get("commission_rate", ""),
        "affiliate_url": product.get("affiliate_url", ""),
        "product_facts": product.get("facts", ""),
        **script,
    }
    job_file = Path("data/jobs") / f"{job_id}.json"
    job_file.parent.mkdir(parents=True, exist_ok=True)
    job_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    validation_text = "✅ valid" if payload.get("validation", {}).get("valid") else "⚠️ review required"
    message = (
        f"📝 Script siap direview\n\nJob: {job_id}\n"
        f"Source opportunity: {opportunity_id}\nProduct: {payload['product']}\n"
        f"Hook: {payload.get('hook', '')}\n\nScript:\n{payload.get('script', '')}\n\n"
        f"Validation: {validation_text}\nCTA: {payload.get('cta', '')}\n"
        f"Disclosure: {payload.get('disclosure', '')}"
    )
    if send_telegram:
        bot = TelegramBot(settings.telegram_bot_token, settings.telegram_chat_id)
        bot.send_approval(message, [[
            {"text": "✅ Approve Script", "callback_data": f"script:{job_id}:approve"},
            {"text": "❌ Reject", "callback_data": f"script:{job_id}:reject"},
            {"text": "🔄 Regenerate", "callback_data": f"script:{job_id}:regenerate"},
        ]])
    print(f"job_id={job_id}")
    print(f"saved={job_file}")
    print("state=SCRIPT_PENDING_APPROVAL")

def _set_opportunity_state(opportunity_id: str, state: str, index: int = 0) -> None:
    path = Path("data/opportunities") / f"{opportunity_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Opportunity file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        if index >= len(payload):
            raise IndexError(f"Opportunity index {index} is out of range")
        payload = payload[index]
        opportunity_id = payload["opportunity_id"]
        path = Path("data/opportunities") / f"{opportunity_id}.json"
    payload["state"] = state
    payload["approval_action"] = state.removeprefix("OPPORTUNITY_").lower()
    payload["approved_by"] = "cli"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"opportunity={opportunity_id} state={state}")

@app.command("approve-opportunity")
def approve_opportunity(
    opportunity_id: str = Option(..., "--id"),
    index: int = Option(0, "--index", min=0),
) -> None:
    """Approve an opportunity from the terminal."""
    _set_opportunity_state(opportunity_id, "OPPORTUNITY_APPROVED", index)

@app.command("reject-opportunity")
def reject_opportunity(
    opportunity_id: str = Option(..., "--id"),
    index: int = Option(0, "--index", min=0),
) -> None:
    """Reject an opportunity from the terminal."""
    _set_opportunity_state(opportunity_id, "OPPORTUNITY_REJECTED", index)

def _set_script_state(job_id: str, state: str) -> None:
    path = Path("data/jobs") / f"{job_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Job file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["state"] = state
    payload["approval_action"] = state.removeprefix("SCRIPT_").lower()
    payload["approved_by"] = "cli"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"job={job_id} state={state}")

@app.command("approve-script")
def approve_script(job_id: str = Option(..., "--job-id")) -> None:
    """Approve a script from the terminal."""
    _set_script_state(job_id, "SCRIPT_APPROVED")

@app.command("reject-script")
def reject_script(job_id: str = Option(..., "--job-id")) -> None:
    """Reject a script from the terminal."""
    _set_script_state(job_id, "SCRIPT_REJECTED")

@app.command("discover")
def discover(
    trend: str = Option("", "--trend"),
    trend_file: Optional[Path] = Option(None, "--trend-file", exists=True, dir_okay=False),
    products_file: Path = Option(..., "--products-file", exists=True, dir_okay=False),
) -> None:
    """Rank local affiliate products against a trend."""
    if not trend and not trend_file:
        raise ValueError("Provide either --trend or --trend-file")
    trend_analysis = {}
    if trend_file:
        trend_analysis = json.loads(trend_file.read_text(encoding="utf-8"))
        if trend_file.name == "selected.json" and trend_analysis.get("state") != "TREND_SELECTED":
            raise ValueError("Selected trend must have state TREND_SELECTED")
        trend = trend_analysis.get("topic") or trend_analysis.get("input_trend", "")
    opportunities = discover_opportunities(
        trend,
        load_products(str(products_file)),
        trend_analysis=trend_analysis,
    )
    for opportunity in opportunities:
        opportunity["trend_analysis"] = trend_analysis
    output_dir = Path("data/opportunities")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{trend.lower().replace(' ', '_')}.json"
    output_file.write_text(json.dumps(opportunities, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(opportunities, ensure_ascii=False, indent=2))
    print(f"saved={output_file}")

@app.command("validate-products")
def validate_products_command(
    products_file: Path = Option(..., "--products-file", exists=True, dir_okay=False),
) -> None:
    """Validate local affiliate product input before discovery."""
    results = validate_products(load_products(str(products_file)))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if any(not item["valid"] for item in results):
        raise SystemExit(1)

@app.command("analyze-trend")
def analyze_trend_command(
    trend: str = Option(..., "--trend"),
    context: str = Option("", "--context"),
) -> None:
    """Analyze a trend hypothesis with the configured OpenRouter model."""
    model = settings.openrouter_discovery_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    result = analyze_trend(provider, trend, context, model)
    output_dir = Path("data/trends")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{trend.lower().replace(' ', '_')}.json"
    output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"saved={output_file}")

@app.command("collect-trends")
def collect_trends(
    source: str = Option("local", "--source"),
    input_file: Optional[Path] = Option(None, "--input", exists=True, dir_okay=False),
) -> None:
    """Collect raw trends from a local source file."""
    if source in {"local", "manual"}:
        trends = collect_local(source, str(input_file) if input_file else None)
    else:
        trends = source_for(source, settings).collect()
    output_dir = Path("data/trends/raw")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{source}.json"
    output_file.write_text(json.dumps(trends, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(trends, ensure_ascii=False, indent=2))
    print(f"saved={output_file}")

@app.command("analyze-trends")
def analyze_trends(input_file: Path = Option(..., "--input", exists=True, dir_okay=False)) -> None:
    """Analyze a batch of collected trends with OpenRouter."""
    raw = json.loads(input_file.read_text(encoding="utf-8"))
    model = settings.openrouter_discovery_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    analyzed = []
    for item in raw:
        result = analyze_trend(provider, item.get("topic", ""), item.get("context", ""), model, [x.strip() for x in settings.trend_categories.split(",") if x.strip()])
        result["source"] = item.get("source", "unknown")
        analyzed.append(result)
    output_dir = Path("data/trends/analyzed")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{input_file.stem}.json"
    output_file.write_text(json.dumps(analyzed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(analyzed, ensure_ascii=False, indent=2))
    print(f"saved={output_file}")

@app.command("rank-trends")
def rank_trends_command(
    input_file: Path = Option(..., "--input", exists=True, dir_okay=False),
    top: int = Option(5, "--top", min=1, max=50),
    category: str = Option("all", "--category", help="Filter category, or use all."),
) -> None:
    """Rank analyzed trends and show the best candidates."""
    analyzed = json.loads(input_file.read_text(encoding="utf-8"))
    ranked = rank_trends(analyzed, top, category)
    output_dir = Path("data/trends/ranked")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{input_file.stem}.json"
    output_file.write_text(json.dumps(ranked, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in ranked:
        print(f"[{item['rank']}] {item.get('topic', '')} — score {item['rank_score']}")
    print(f"saved={output_file}")

@app.command("select-trend")
def select_trend(
    input_file: Path = Option(..., "--input", exists=True, dir_okay=False),
    rank: int = Option(..., "--rank", min=1),
) -> None:
    """Select one ranked trend for product discovery."""
    ranked = json.loads(input_file.read_text(encoding="utf-8"))
    if not isinstance(ranked, list):
        raise ValueError("Ranked trends file must contain a JSON list")
    selected = next((item for item in ranked if item.get("rank") == rank), None)
    if selected is None:
        raise ValueError(f"Rank {rank} is not available in {input_file}")
    selected = dict(selected)
    selected["state"] = "TREND_SELECTED"
    selected["selected_rank"] = rank
    output_file = Path("data/trends") / "selected.json"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(selected, ensure_ascii=False, indent=2))
    print(f"saved={output_file}")

@app.command("generate-script")
def generate_script_command(
    mode: str = Option("affiliate_review", "--mode", help=f"Content mode: {', '.join(MODES)}"),
    trend: str = Option(..., "--trend", help="Current trend or content theme."),
    product: str = Option(..., "--product", help="Affiliate product name."),
    price: str = Option("", "--price"),
    commission: str = Option("", "--commission"),
    product_facts: str = Option("", "--product-facts"),
    audience: str = Option("pengguna TikTok Indonesia", "--audience"),
    duration: int = Option(20, "--duration", min=10, max=60, help="Target video duration in seconds."),
) -> None:
    """Generate a structured affiliate review script."""
    model = settings.openrouter_script_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    result = generate_script(
        provider,
        trend=trend,
        product=product,
        price=price,
        commission=commission,
        product_facts=product_facts,
        audience=audience,
        duration_seconds=duration,
        mode=mode,
        model=model,
    )
    import json
    print(json.dumps(result, ensure_ascii=False, indent=2))

@app.command("run")
def run_workflow(
    source: str = Option("local", "--source"),
    input_file: Path = Option(Path("data/trends/sources/local.example.json"), "--input"),
    products_file: Path = Option(Path("data/products/products.example.json"), "--products-file"),
    top: int = Option(5, "--top", min=1, max=50),
    duration: int = Option(20, "--duration", min=10, max=60),
) -> None:
    """Run the interactive CLI workflow without Telegram or GUI."""
    raw = collect_local(source, str(input_file))
    raw_file = Path("data/trends/raw") / f"{source}.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    model = settings.openrouter_discovery_model or "openrouter/free"
    provider = OpenRouterProvider(settings.openrouter_api_key)
    analyzed = []
    print(f"Analyzing {len(raw)} trend(s)...")
    for item in raw:
        result = analyze_trend(provider, item.get("topic", ""), item.get("context", ""), model)
        result["source"] = item.get("source", source)
        analyzed.append(result)
    analyzed_file = Path("data/trends/analyzed") / f"{source}.json"
    analyzed_file.parent.mkdir(parents=True, exist_ok=True)
    analyzed_file.write_text(json.dumps(analyzed, ensure_ascii=False, indent=2), encoding="utf-8")
    ranked = rank_trends(analyzed, top)
    ranked_file = Path("data/trends/ranked") / f"{source}.json"
    ranked_file.parent.mkdir(parents=True, exist_ok=True)
    ranked_file.write_text(json.dumps(ranked, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nTop trends:")
    for item in ranked:
        print(f"[{item['rank']}] {item.get('topic', '')} — score {item['rank_score']}")
    trend_rank = int(input("\nPilih trend [nomor]: "))
    selected = next((item for item in ranked if item.get("rank") == trend_rank), None)
    if selected is None:
        raise ValueError("Trend rank tidak tersedia")
    selected = dict(selected)
    selected["state"] = "TREND_SELECTED"
    selected["selected_rank"] = trend_rank
    selected_file = Path("data/trends/selected.json")
    selected_file.parent.mkdir(parents=True, exist_ok=True)
    selected_file.write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")

    products = load_products(str(products_file))
    opportunities = discover_opportunities(selected.get("topic", ""), products, selected)
    print("\nProduk yang cocok:")
    for index, item in enumerate(opportunities, start=1):
        product = item["product"]
        print(f"[{index}] {product.get('name', '')} — score {item['scores']['total']} — komisi {product.get('commission_rate', '')}%")
    product_index = int(input("\nPilih produk [nomor]: ")) - 1
    if product_index < 0 or product_index >= len(opportunities):
        raise ValueError("Nomor produk tidak tersedia")
    opportunity = opportunities[product_index]
    opportunity_id = f"opp_{uuid4().hex[:10]}"
    opportunity["opportunity_id"] = opportunity_id
    opportunity["state"] = "OPPORTUNITY_APPROVED"
    opportunity["approved_by"] = "cli"
    opportunity_file = Path("data/opportunities") / f"{opportunity_id}.json"
    opportunity_file.parent.mkdir(parents=True, exist_ok=True)
    opportunity_file.write_text(json.dumps(opportunity, ensure_ascii=False, indent=2), encoding="utf-8")

    product = opportunity["product"]
    script = generate_script(
        provider,
        trend=opportunity.get("trend", ""),
        product=product.get("name", ""),
        price=product.get("price", ""),
        commission=f"{product.get('commission_rate', '')}%",
        product_facts=product.get("facts", ""),
        audience=selected.get("audience", "pengguna TikTok Indonesia"),
        duration_seconds=duration,
        mode="affiliate_review",
        model=settings.openrouter_script_model or "openrouter/free",
    )
    job_id = f"job_{uuid4().hex[:10]}"
    job = {
        "job_id": job_id,
        "state": "SCRIPT_PENDING_APPROVAL",
        "source_opportunity_id": opportunity_id,
        "trend": opportunity.get("trend", ""),
        "product": product.get("name", ""),
        "price": product.get("price", ""),
        "commission": product.get("commission_rate", ""),
        "affiliate_url": product.get("affiliate_url", ""),
        "product_facts": product.get("facts", ""),
        **script,
    }
    job_file = Path("data/jobs") / f"{job_id}.json"
    job_file.parent.mkdir(parents=True, exist_ok=True)
    job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nScript dibuat untuk {product.get('name', '')}:\n{job.get('script', '')}")
    print(f"Validation: {job.get('validation', {})}")
    if input("Approve script? [y/N]: ").strip().lower() != "y":
        job["state"] = "SCRIPT_REJECTED"
        job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Script ditolak. job_id={job_id}")
        return
    job["state"] = "SCRIPT_APPROVED"
    job["approved_by"] = "cli"
    job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    readiness = validate_video_readiness(job)
    print(json.dumps(readiness, ensure_ascii=False, indent=2))
    if not readiness["ready"]:
        print(f"Job belum siap untuk video. job_id={job_id}")
        return
    video_path = render_mock_video(job)
    job["video_provider"] = "mock_ffmpeg"
    job["video_path"] = video_path
    job["state"] = "VIDEO_PENDING_APPROVAL"
    job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nVideo mock dibuat: {video_path}")
    print(f"job_id={job_id} state=VIDEO_PENDING_APPROVAL")

@app.command("resume")
def resume_workflow(
    products_file: Path = Option(Path("data/products/products.example.json"), "--products-file"),
    duration: int = Option(20, "--duration", min=10, max=60),
) -> None:
    """Resume the CLI workflow from data/trends/selected.json."""
    selected_file = Path("data/trends/selected.json")
    if not selected_file.exists():
        raise FileNotFoundError("No selected trend checkpoint. Run trend2video run or select-trend first.")
    selected = json.loads(selected_file.read_text(encoding="utf-8"))
    if selected.get("state") != "TREND_SELECTED":
        raise ValueError("selected.json must have state TREND_SELECTED")
    opportunities = discover_opportunities(selected.get("topic", ""), load_products(str(products_file)), selected)
    print("\nProduk yang cocok:")
    for index, item in enumerate(opportunities, start=1):
        product = item["product"]
        print(f"[{index}] {product.get('name', '')} — score {item['scores']['total']} — komisi {product.get('commission_rate', '')}%")
    product_index = int(input("\nPilih produk [nomor]: ")) - 1
    if product_index < 0 or product_index >= len(opportunities):
        raise ValueError("Nomor produk tidak tersedia")
    opportunity = dict(opportunities[product_index])
    opportunity_id = f"opp_{uuid4().hex[:10]}"
    opportunity.update({"opportunity_id": opportunity_id, "state": "OPPORTUNITY_APPROVED", "approved_by": "cli"})
    opportunity_file = Path("data/opportunities") / f"{opportunity_id}.json"
    opportunity_file.parent.mkdir(parents=True, exist_ok=True)
    opportunity_file.write_text(json.dumps(opportunity, ensure_ascii=False, indent=2), encoding="utf-8")
    product = opportunity["product"]
    provider = OpenRouterProvider(settings.openrouter_api_key)
    script = generate_script(
        provider, trend=opportunity.get("trend", ""), product=product.get("name", ""),
        price=product.get("price", ""), commission=f"{product.get('commission_rate', '')}%",
        product_facts=product.get("facts", ""), audience=selected.get("audience", "pengguna TikTok Indonesia"),
        duration_seconds=duration, mode="affiliate_review",
        model=settings.openrouter_script_model or "openrouter/free",
    )
    job_id = f"job_{uuid4().hex[:10]}"
    job = {"job_id": job_id, "state": "SCRIPT_PENDING_APPROVAL", "source_opportunity_id": opportunity_id,
           "trend": opportunity.get("trend", ""), "product": product.get("name", ""),
           "price": product.get("price", ""), "commission": product.get("commission_rate", ""),
           "affiliate_url": product.get("affiliate_url", ""), "product_facts": product.get("facts", ""), **script}
    job_file = Path("data/jobs") / f"{job_id}.json"
    job_file.parent.mkdir(parents=True, exist_ok=True)
    job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nScript dibuat:\n{job.get('script', '')}\nValidation: {job.get('validation', {})}")
    if input("Approve script? [y/N]: ").strip().lower() != "y":
        job["state"] = "SCRIPT_REJECTED"
        job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Script ditolak. job_id={job_id}")
        return
    job["state"] = "SCRIPT_APPROVED"
    job["approved_by"] = "cli"
    readiness = validate_video_readiness(job)
    print(json.dumps(readiness, ensure_ascii=False, indent=2))
    if not readiness["ready"]:
        job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Job belum siap untuk video. job_id={job_id}")
        return
    video_path = render_mock_video(job)
    job.update({"video_provider": "mock_ffmpeg", "video_path": video_path, "state": "VIDEO_PENDING_APPROVAL"})
    job_file.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Video mock dibuat: {video_path}")
    print(f"job_id={job_id} state=VIDEO_PENDING_APPROVAL")

def main() -> None:
    app()

if __name__ == "__main__":
    main()
