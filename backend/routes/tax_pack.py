"""Tax Season Pack — public pre-order rail.

A standalone launch funnel for an upcoming crypto tax export bundle:
  * CSV/PDF of all crypto invoice income with USD-at-receipt cost basis
  * Pre-filled IRS Form 8949 (crypto disposals) for paid invoices
  * One-click filing-ready bundle delivered before April 15

Pre-orders collect a **refundable $29 deposit** via Stripe Checkout
(`mode=payment`). The deposit locks the 50%-off founder price ($29 vs the
planned $99 list). Users can fall back to an email-only waitlist if they
don't want to commit a payment.

This route runs **unauthenticated** because the page is the top-of-funnel:
anyone — including users without a Quill account — can pre-order.
"""
from __future__ import annotations

import logging
import os
import re
import secrets
from datetime import timedelta
from typing import Optional

import stripe
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr

from db import db
from utils import iso, now_utc

# Abandoned-checkout pre-orders are reaped after this window (BSON Date TTL).
PENDING_TTL_HOURS = 24

router = APIRouter(prefix="/tax-pack", tags=["tax-pack"])
logger = logging.getLogger("quill.tax_pack")

stripe.api_key = os.environ.get("STRIPE_API_KEY")
APP_BASE_URL = os.environ.get("APP_BASE_URL", "").rstrip("/")

DEPOSIT_USD = 29
LIST_PRICE_USD = 99
TARGET_PREORDERS = 100  # social-proof goal


# --- Request models ---
class PreorderRequest(BaseModel):
    email: EmailStr
    name: Optional[str] = None


class WaitlistRequest(BaseModel):
    email: EmailStr
    name: Optional[str] = None


class SyncRequest(BaseModel):
    session_id: str


# --- Helpers ---
def _success_url() -> str:
    base = APP_BASE_URL or ""
    return f"{base}/tax-pack?tp_session_id={{CHECKOUT_SESSION_ID}}"


def _cancel_url() -> str:
    base = APP_BASE_URL or ""
    return f"{base}/tax-pack?tp_cancelled=1"


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(10)}"


# --- Routes ---
@router.get("/stats")
async def stats():
    """Public social-proof counter — total paid pre-orders + waitlist size."""
    paid = await db.tax_pack_preorders.count_documents({"status": "paid"})
    waitlist = await db.tax_pack_preorders.count_documents({"status": "waitlist"})
    return {
        "paid_count": paid,
        "waitlist_count": waitlist,
        "target": TARGET_PREORDERS,
        "deposit_usd": DEPOSIT_USD,
        "list_price_usd": LIST_PRICE_USD,
    }


@router.post("/preorder")
async def preorder(body: PreorderRequest):
    """Create a Stripe Checkout session for the $29 refundable deposit."""
    if not stripe.api_key:
        raise HTTPException(503, "Payments are not configured on this server")

    email = body.email.lower().strip()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Invalid email")

    pre_id = _new_id("tp")
    doc = {
        "id": pre_id,
        "email": email,
        "name": (body.name or "").strip() or None,
        "status": "pending",
        "amount_usd": DEPOSIT_USD,
        "stripe_session_id": None,
        "created_at": iso(now_utc()),
        "paid_at": None,
        # BSON Date — used by the TTL index to reap abandoned-checkout docs.
        # Cleared via $unset on payment in /sync and apply_paid_preorder_from_webhook.
        "expires_at": now_utc() + timedelta(hours=PENDING_TTL_HOURS),
    }

    try:
        session = await stripe.checkout.Session.create_async(
            mode="payment",
            payment_method_types=["card"],
            customer_email=email,
            line_items=[
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": "usd",
                        "unit_amount": DEPOSIT_USD * 100,
                        "product_data": {
                            "name": "Quill Tax Season Pack · Founder Pre-order",
                            "description": (
                                "Refundable $29 deposit. Locks the $29 founder "
                                "price (vs $99 list) for the 2025 Tax Season Pack."
                            ),
                        },
                    },
                }
            ],
            metadata={
                "product": "tax_pack",
                "preorder_id": pre_id,
                "email": email,
            },
            payment_intent_data={
                "metadata": {
                    "product": "tax_pack",
                    "preorder_id": pre_id,
                    "email": email,
                },
            },
            allow_promotion_codes=True,
            success_url=_success_url(),
            cancel_url=_cancel_url(),
        )
    except Exception as exc:
        logger.exception("Tax Pack pre-order checkout create failed")
        raise HTTPException(502, f"Stripe error: {exc}") from exc

    doc["stripe_session_id"] = session.id
    await db.tax_pack_preorders.insert_one(doc)

    return {
        "preorder_id": pre_id,
        "session_id": session.id,
        "url": session.url,
        "amount_usd": DEPOSIT_USD,
    }


@router.post("/waitlist")
async def waitlist(body: WaitlistRequest):
    """Email-only fallback for users not ready to commit a deposit."""
    email = body.email.lower().strip()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Invalid email")

    existing = await db.tax_pack_preorders.find_one(
        {"email": email}, {"_id": 0, "status": 1}
    )
    if existing:
        # Idempotent: don't 4xx, just acknowledge.
        return {"ok": True, "status": existing.get("status", "waitlist")}

    await db.tax_pack_preorders.insert_one(
        {
            "id": _new_id("tpw"),
            "email": email,
            "name": (body.name or "").strip() or None,
            "status": "waitlist",
            "amount_usd": 0,
            "stripe_session_id": None,
            "created_at": iso(now_utc()),
            "paid_at": None,
        }
    )
    return {"ok": True, "status": "waitlist"}


@router.post("/sync")
async def sync(body: SyncRequest):
    """Post-redirect verifier called by the landing page after Stripe checkout.

    Idempotent — safe to call repeatedly. Marks the pre-order `paid` once
    Stripe confirms the session was completed. The Stripe webhook is the
    authoritative path; this endpoint is for instant UX feedback.

    NOTE: intentionally unauthenticated. `/tax-pack` is a public top-of-funnel
    landing page (anyone can pre-order without a Quill account). The Stripe
    `session_id` itself is the capability token — it is only delivered to the
    paying browser via Stripe's `success_url` redirect and is validated against
    `metadata.product == 'tax_pack'` before any DB write.
    """
    if not stripe.api_key:
        raise HTTPException(503, "Payments are not configured on this server")
    sid = (body.session_id or "").strip()
    if not sid.startswith("cs_"):
        raise HTTPException(400, "Invalid Stripe session id")

    try:
        session = await stripe.checkout.Session.retrieve_async(sid)
    except Exception as exc:
        logger.exception("Tax Pack session retrieve failed")
        raise HTTPException(502, f"Stripe error: {exc}") from exc

    meta = session.get("metadata") or {}
    if meta.get("product") != "tax_pack":
        raise HTTPException(400, "Not a Tax Pack session")

    pre_id = meta.get("preorder_id")
    if not pre_id:
        raise HTTPException(400, "Pre-order id missing from session")

    paid = session.get("payment_status") == "paid"
    update = {
        "stripe_session_id": session.id,
        "stripe_payment_intent": session.get("payment_intent"),
    }
    unset: dict = {}
    if paid:
        update["status"] = "paid"
        update["paid_at"] = iso(now_utc())
        # Stop the TTL reaper from deleting this doc.
        unset["expires_at"] = ""
    mongo_update: dict = {"$set": update}
    if unset:
        mongo_update["$unset"] = unset
    await db.tax_pack_preorders.update_one({"id": pre_id}, mongo_update)

    return {
        "preorder_id": pre_id,
        "paid": paid,
        "payment_status": session.get("payment_status"),
        "amount_usd": DEPOSIT_USD,
    }


async def apply_paid_preorder_from_webhook(session_obj: dict) -> None:
    """Called by the Stripe webhook for `checkout.session.completed`
    events whose metadata.product == 'tax_pack'. Marks the pre-order paid.
    """
    meta = session_obj.get("metadata") or {}
    pre_id = meta.get("preorder_id")
    if not pre_id:
        return
    await db.tax_pack_preorders.update_one(
        {"id": pre_id},
        {
            "$set": {
                "status": "paid",
                "paid_at": iso(now_utc()),
                "stripe_session_id": session_obj.get("id"),
                "stripe_payment_intent": session_obj.get("payment_intent"),
            },
            # Stop the TTL reaper from deleting this paid doc.
            "$unset": {"expires_at": ""},
        },
    )
