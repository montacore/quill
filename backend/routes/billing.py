"""Stripe SaaS subscription routes for the Quill platform.

⚠️ IMPORTANT — STRIPE IS ONLY FOR PLATFORM SUBSCRIPTIONS.
Creators paying Quill $12/mo (Pro) or $39/mo (Team) for advanced features.
The creator → client invoice flow stays strictly Direct-Wallet crypto.
"""
import os
from typing import Optional

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request

from db import db
from deps import current_user
from utils import iso, now_utc

router = APIRouter(prefix="/billing", tags=["billing"])

stripe.api_key = os.environ.get("STRIPE_API_KEY")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET")

# In-memory cache of price IDs keyed by f"{tier}:{interval}" -> stripe price id.
PRICE_IDS: dict[str, str] = {}

# Annual = 10 x monthly (2 months free).
TIERS = {
    "pro": {
        "name": "Quill Pro",
        "monthly": {"lookup_key": "quill_pro_monthly", "unit_amount": 1200, "interval": "month"},
        "annual": {"lookup_key": "quill_pro_annual", "unit_amount": 12000, "interval": "year"},
        "max_invoices_per_month": None,  # unlimited
        "watermark": False,
    },
    "team": {
        "name": "Quill Team",
        "monthly": {"lookup_key": "quill_team_monthly", "unit_amount": 3900, "interval": "month"},
        "annual": {"lookup_key": "quill_team_annual", "unit_amount": 39000, "interval": "year"},
        "max_invoices_per_month": None,
        "watermark": False,
    },
}

INTERVALS = ("monthly", "annual")
FREE_MAX_INVOICES_PER_MONTH = 3


def _lookup_to_tier(lookup_key: str) -> Optional[str]:
    for t, cfg in TIERS.items():
        if cfg["monthly"]["lookup_key"] == lookup_key or cfg["annual"]["lookup_key"] == lookup_key:
            return t
    return None


async def ensure_prices() -> dict[str, str]:
    """Idempotently create Stripe Product + Price per (tier, interval).

    Returns a mapping like {"pro:monthly": "price_...", "pro:annual": "price_..."}.
    """
    needed = [(t, i) for t in TIERS for i in INTERVALS]
    if all(f"{t}:{i}" in PRICE_IDS for t, i in needed):
        return PRICE_IDS
    for tier, cfg in TIERS.items():
        # One product per tier; two prices (monthly + annual) underneath.
        product = None
        for interval in INTERVALS:
            key = f"{tier}:{interval}"
            if key in PRICE_IDS:
                continue
            pcfg = cfg[interval]
            existing = stripe.Price.list(lookup_keys=[pcfg["lookup_key"]], active=True, limit=1)
            if existing.data:
                PRICE_IDS[key] = existing.data[0].id
                continue
            if product is None:
                product = stripe.Product.create(name=cfg["name"], metadata={"tier": tier})
            price = stripe.Price.create(
                product=product.id,
                unit_amount=pcfg["unit_amount"],
                currency="usd",
                recurring={"interval": pcfg["interval"]},
                lookup_key=pcfg["lookup_key"],
                metadata={"tier": tier, "interval": interval},
            )
            PRICE_IDS[key] = price.id
    return PRICE_IDS


async def _ensure_stripe_customer(user: dict) -> str:
    """Get or create Stripe customer for this user."""
    existing = user.get("stripe_customer_id")
    if existing:
        return existing
    cust = stripe.Customer.create(
        email=user["email"],
        name=user.get("name"),
        metadata={"user_id": user["user_id"]},
    )
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"stripe_customer_id": cust.id}},
    )
    return cust.id


@router.get("/status")
async def billing_status(user=Depends(current_user)):
    tier = user.get("subscription_tier") or "free"
    return {
        "tier": tier,
        "interval": user.get("subscription_interval") or "monthly",
        "status": user.get("subscription_status"),
        "current_period_end": user.get("subscription_current_period_end"),
        "limits": {
            "max_invoices_per_month": (
                FREE_MAX_INVOICES_PER_MONTH if tier == "free" else None
            ),
            "watermark": tier == "free",
        },
    }


@router.get("/plans")
async def list_plans():
    return {
        "free": {
            "name": "Free",
            "price_usd": 0,
            "price_usd_annual": 0,
            "features": [
                "3 invoices / month",
                "Direct Wallet crypto payments",
                "Splits & wallet ledger",
                '"Powered by Quill" footer on invoices',
            ],
            "max_invoices_per_month": FREE_MAX_INVOICES_PER_MONTH,
        },
        "pro": {
            "name": "Pro",
            "price_usd": 12,
            "price_usd_annual": 120,  # 2 months free
            "features": [
                "Unlimited invoices",
                "No Quill branding",
                "Priority email support",
                "AI follow-up drafts",
            ],
            "max_invoices_per_month": None,
        },
        "team": {
            "name": "Team",
            "price_usd": 39,
            "price_usd_annual": 390,  # 2 months free
            "features": [
                "Everything in Pro",
                "Unlimited collaborators & splits",
                "Multi-platform sync",
                "Tax export bundle",
            ],
            "max_invoices_per_month": None,
        },
    }


@router.post("/create-checkout-session")
async def create_checkout_session(request: Request, user=Depends(current_user)):
    body = await request.json() if await request.body() else {}
    tier = body.get("tier")
    interval = (body.get("interval") or "monthly").lower()
    if tier not in TIERS:
        raise HTTPException(400, "Invalid tier")
    if interval not in INTERVALS:
        raise HTTPException(400, "Invalid interval (monthly|annual)")
    origin = body.get("origin_url") or str(request.headers.get("origin", "")).rstrip("/")
    if not origin:
        raise HTTPException(400, "origin_url required")
    success_url = f"{origin}/settings?billing=success&session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{origin}/pricing?billing=cancel"

    try:
        prices = await ensure_prices()
        customer_id = await _ensure_stripe_customer(user)
        price_id = prices[f"{tier}:{interval}"]

        session = stripe.checkout.Session.create(
            mode="subscription",
            customer=customer_id,
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=success_url,
            cancel_url=cancel_url,
            allow_promotion_codes=True,
            # Stripe Tax — once the user registers in their jurisdictions on the
            # Stripe dashboard, Stripe automatically calculates & collects sales
            # tax / VAT / GST. Until then, Stripe will compute zero tax.
            automatic_tax={"enabled": True},
            billing_address_collection="required",
            tax_id_collection={"enabled": True},
            customer_update={"address": "auto", "name": "auto"},
            metadata={"user_id": user["user_id"], "tier": tier, "interval": interval},
            subscription_data={"metadata": {"user_id": user["user_id"], "tier": tier, "interval": interval}},
        )
    except stripe.error.StripeError as e:
        raise HTTPException(502, getattr(e, "user_message", None) or str(e))
    return {"url": session.url, "session_id": session.id}


@router.post("/portal")
async def create_portal_session(request: Request, user=Depends(current_user)):
    body = await request.json() if await request.body() else {}
    origin = body.get("origin_url") or str(request.headers.get("origin", "")).rstrip("/")
    return_url = body.get("return_url") or f"{origin}/settings"
    customer_id = user.get("stripe_customer_id")
    if not customer_id:
        raise HTTPException(400, "No active subscription — start with /create-checkout-session")
    try:
        portal = stripe.billing_portal.Session.create(
            customer=customer_id,
            return_url=return_url,
        )
    except stripe.error.InvalidRequestError as e:
        # Customer portal must be configured in dashboard in test mode.
        raise HTTPException(400, f"Stripe portal not configured: {e.user_message or str(e)}")
    return {"url": portal.url}


@router.post("/sync-checkout")
async def sync_checkout(request: Request, user=Depends(current_user)):
    """After a successful Checkout redirect, poll Stripe directly so the user sees
    their new tier without waiting on a webhook (handy in test mode)."""
    body = await request.json() if await request.body() else {}
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(400, "session_id required")
    try:
        session = stripe.checkout.Session.retrieve(
            session_id, expand=["subscription", "subscription.items.data.price"]
        )
    except stripe.error.StripeError as e:
        raise HTTPException(502, getattr(e, "user_message", None) or str(e))
    if session.metadata.get("user_id") != user["user_id"]:
        raise HTTPException(403, "Session does not belong to this user")
    if session.status != "complete" or not session.subscription:
        return {"ok": False, "tier": user.get("subscription_tier", "free")}
    await _apply_subscription(session.subscription)
    fresh = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return {
        "ok": True,
        "tier": fresh.get("subscription_tier", "free"),
        "status": fresh.get("subscription_status"),
    }


async def _apply_subscription(sub):
    """Persist subscription state to the user doc."""
    user_id = (sub.get("metadata") or {}).get("user_id")
    if not user_id:
        # Fall back to looking up by stripe_customer_id
        cust_id = sub.get("customer")
        u = await db.users.find_one({"stripe_customer_id": cust_id}, {"_id": 0})
        if not u:
            return
        user_id = u["user_id"]
    # Tier + interval from price lookup_key
    tier = "free"
    interval = "monthly"
    items = (sub.get("items") or {}).get("data") or []
    if items:
        price = items[0].get("price") or {}
        lookup = price.get("lookup_key") or ""
        matched = _lookup_to_tier(lookup)
        if matched:
            tier = matched
            interval = "annual" if lookup.endswith("_annual") else "monthly"
    status = sub.get("status")
    if status in ("canceled", "incomplete_expired", "unpaid"):
        tier = "free"
    cpe = sub.get("current_period_end")
    from datetime import datetime, timezone as tz
    cpe_iso = (
        datetime.fromtimestamp(cpe, tz=tz.utc).isoformat() if cpe else None
    )
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {
            "subscription_tier": tier,
            "subscription_interval": interval,
            "subscription_status": status,
            "stripe_subscription_id": sub.get("id"),
            "subscription_current_period_end": cpe_iso,
        }},
    )


@router.post("/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")
    if STRIPE_WEBHOOK_SECRET:
        try:
            event = stripe.Webhook.construct_event(payload, sig_header, STRIPE_WEBHOOK_SECRET)
        except (ValueError, stripe.error.SignatureVerificationError):
            raise HTTPException(400, "Invalid signature")
    else:
        # No webhook secret configured — accept the event but only for non-prod use.
        import json
        try:
            event = json.loads(payload or b"{}")
        except (ValueError, TypeError):
            raise HTTPException(400, "Invalid payload")

    if not isinstance(event, dict) or "type" not in event or "data" not in event:
        raise HTTPException(400, "Invalid payload")

    etype = event["type"]
    data = (event.get("data") or {}).get("object") or {}

    if etype == "checkout.session.completed":
        if data.get("mode") == "subscription" and data.get("subscription"):
            sub = stripe.Subscription.retrieve(
                data["subscription"], expand=["items.data.price"]
            )
            await _apply_subscription(sub)
    elif etype in ("customer.subscription.created", "customer.subscription.updated"):
        sub = stripe.Subscription.retrieve(data["id"], expand=["items.data.price"])
        await _apply_subscription(sub)
    elif etype == "customer.subscription.deleted":
        cust_id = data.get("customer")
        await db.users.update_one(
            {"stripe_customer_id": cust_id},
            {"$set": {
                "subscription_tier": "free",
                "subscription_status": "canceled",
                "stripe_subscription_id": None,
            }},
        )
    return {"received": True}
