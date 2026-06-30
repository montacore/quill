"""AI helpers — follow-up email drafts + revenue forecast + invoice drafting (Claude Sonnet 4.5)."""
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Dict

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from emergentintegrations.llm.chat import LlmChat, UserMessage

from config import EMERGENT_LLM_KEY
from db import db
from deps import current_user

logger = logging.getLogger("quill")
router = APIRouter(prefix="/ai", tags=["ai"])


class InvoiceDraftRequest(BaseModel):
    prompt: str


def _require_pro(user: dict) -> None:
    """Soft paywall: AI Invoice Assistant is gated to Pro / Team subscribers."""
    tier = (user.get("subscription_tier") or "free").lower()
    if tier not in ("pro", "team", "studio"):
        raise HTTPException(
            status_code=402,
            detail="AI Invoice Assistant is a Pro feature. Upgrade to unlock unlimited AI drafts.",
        )


def _strip_json_fence(text: str) -> str:
    """Claude sometimes wraps JSON in ```json ... ``` fences — strip them."""
    text = text.strip()
    if text.startswith("```"):
        # remove opening fence (``` or ```json) and trailing fence
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


@router.post("/followup/{invoice_id}")
async def ai_followup(invoice_id: str, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"followup-{invoice_id}",
        system_message=(
            "You are a friendly, professional invoice follow-up assistant for creators. "
            "Write a short polite email (max 120 words). Plain text. No subject line. "
            "Tone: warm, confident, never desperate."
        ),
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    msg = UserMessage(
        text=(
            f"Draft a follow-up email from {user['name']} to {inv['client_name']} ({inv['client_email']}) "
            f"about invoice {inv['number']} totaling {inv['total']:.2f} {inv['currency']}, "
            f"due {inv.get('due_date') or 'soon'}. Current status: {inv['status']}. "
            f"Mention they can pay easily through the link in the original email."
        )
    )
    try:
        text = await chat.send_message(msg)
    except Exception as e:
        logger.error(f"AI followup failed: {e}")
        raise HTTPException(500, "AI service unavailable")
    return {"draft": text}


@router.post("/forecast")
async def ai_forecast(user=Depends(current_user)):
    invoices = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(500)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(500)
    paid_total = sum(float(i["total"]) for i in invoices if i.get("status") == "paid")
    pending_total = sum(float(i["total"]) for i in invoices if i.get("status") in ("sent", "overdue"))
    by_platform: Dict[str, float] = {}
    for r in revenue:
        by_platform[r["platform"]] = by_platform.get(r["platform"], 0) + float(r["amount"])

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"forecast-{user['user_id']}",
        system_message=(
            "You are Quill's revenue analyst. "
            "Given a creator's earnings data, write a SHORT (max 180 words) confident forecast: "
            "1) 30-day revenue projection (one number with reasoning), "
            "2) top growth lever, "
            "3) one specific tactical suggestion. "
            "Use plain text, no markdown, no headings. Speak directly to the creator ('you')."
        ),
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    msg = UserMessage(
        text=(
            f"Creator: {user['name']} ({user.get('country', 'US')}). "
            f"Paid invoice revenue total: ${paid_total:.2f}. "
            f"Pending invoices: ${pending_total:.2f}. "
            f"Platform revenue last ~6 months: {by_platform}. "
            f"Provide forecast & 1 tactical suggestion."
        )
    )
    try:
        text = await chat.send_message(msg)
    except Exception as e:
        logger.error(f"AI forecast failed: {e}")
        raise HTTPException(500, "AI service unavailable")
    return {"forecast": text}


INVOICE_DRAFT_SYSTEM = """You are Quill's AI Invoice Assistant. You convert a creator's
free-text description of work into a STRICTLY structured invoice draft.

Rules:
- Respond with ONLY a single JSON object — no prose, no markdown, no code fences.
- Always include these keys (use empty string / empty list when unknown):
  {
    "client_name": string,
    "client_email": string,
    "currency": string (3-letter ISO, default "USD"),
    "tax_percent": number (default 0),
    "due_date": string ("YYYY-MM-DD" or ""),
    "notes": string,
    "items": [ { "description": string, "quantity": number, "unit_price": number } ]
  }
- Infer reasonable line items from the prompt. Split bundled work into separate items
  when the user describes multiple deliverables. Use quantity=1 unless the user
  explicitly says hours / units.
- Currency: detect from symbols ($, €, £, ₹) or codes. Default to USD.
- Dates: convert "next Friday", "in 30 days", "end of month" into an absolute
  YYYY-MM-DD using TODAY as the reference date provided in the user message.
- Do NOT invent client emails. Leave client_email empty if the user did not
  give one.
- Never include trailing commas or comments. Pure JSON only.
"""


def _coerce_item(raw: dict) -> dict:
    return {
        "description": str(raw.get("description") or "").strip(),
        "quantity": float(raw.get("quantity") or 1),
        "unit_price": float(raw.get("unit_price") or 0),
    }


def _coerce_draft(parsed: dict) -> dict:
    items_raw = parsed.get("items") or []
    if not isinstance(items_raw, list):
        items_raw = []
    items = [_coerce_item(i) for i in items_raw if isinstance(i, dict)]
    if not items:
        items = [{"description": "", "quantity": 1, "unit_price": 0}]
    return {
        "client_name": str(parsed.get("client_name") or "").strip(),
        "client_email": str(parsed.get("client_email") or "").strip(),
        "currency": (str(parsed.get("currency") or "USD").upper().strip())[:3] or "USD",
        "tax_percent": float(parsed.get("tax_percent") or 0),
        "due_date": str(parsed.get("due_date") or "").strip(),
        "notes": str(parsed.get("notes") or "").strip(),
        "items": items,
    }


@router.post("/invoice-draft")
async def ai_invoice_draft(payload: InvoiceDraftRequest, user=Depends(current_user)):
    """Pro/Team-only: turn a natural-language prompt into a structured invoice draft."""
    _require_pro(user)

    prompt = (payload.prompt or "").strip()
    if len(prompt) < 5:
        raise HTTPException(400, "Prompt too short — describe the work in a sentence or two.")
    if len(prompt) > 2000:
        raise HTTPException(400, "Prompt too long — keep it under 2000 characters.")

    today = datetime.now(timezone.utc).date().isoformat()
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"invoice-draft-{user['user_id']}-{uuid.uuid4().hex[:8]}",
        system_message=INVOICE_DRAFT_SYSTEM,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    msg = UserMessage(
        text=f"TODAY: {today}\n\nCreator note:\n{prompt}\n\nReturn the JSON object now."
    )

    try:
        raw = await chat.send_message(msg)
    except Exception as e:
        logger.error(f"AI invoice draft failed: {e}")
        raise HTTPException(503, "AI service unavailable. Please try again in a moment.")

    cleaned = _strip_json_fence(raw or "")
    try:
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("LLM returned non-object JSON")
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning(f"AI invoice draft returned invalid JSON: {e!r} :: {cleaned[:300]!r}")
        raise HTTPException(502, "AI returned an unreadable draft. Try rephrasing your prompt.")

    return {"draft": _coerce_draft(parsed)}
