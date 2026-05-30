"""AI helpers — follow-up email drafts + revenue forecast (Claude Sonnet 4.5)."""
import logging
from typing import Dict

from fastapi import APIRouter, HTTPException, Depends
from emergentintegrations.llm.chat import LlmChat, UserMessage

from ..config import EMERGENT_LLM_KEY
from ..db import db
from ..deps import current_user

logger = logging.getLogger("lumen")
router = APIRouter(prefix="/ai", tags=["ai"])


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
            "You are Lumen's revenue analyst. "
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
