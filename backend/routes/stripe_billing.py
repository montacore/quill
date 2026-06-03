"""Stripe Hosted Checkout + Customer Portal billing rail for Quill.

Runs in PARALLEL with the native crypto-only subscription rail in `billing.py`.
Pro ($12/mo, $120/yr) and Team ($29/mo, $290/yr) — same prices, but paid in fiat
through Stripe Checkout. On success we activate the same `subscription_tier`
fields the crypto rail uses so the rest of the app (paywalls, watermarks, AI
gates) doesn't care which rail paid.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone, timedelta
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from db import db
from deps import current_user
from utils import iso, now_utc

router = APIRouter(prefix="/stripe", tags=["stripe"])
logger = logging.getLogger("quill.stripe")

stripe.api_key = os.environ.get("STRIPE_API_KEY")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET") or ""
APP_BASE_URL = os.environ.get("APP_BASE_URL", "").rstrip("/")

# Mirror of billing.py TIERS so this rail can run standalone.
TIERS = {
    "pro":  {"name": "Quill Pro",  "monthly": 12, "annual": 120},
    "team": {"name": "Quill Team", "monthly": 29, "annual": 290},
}
INTERVALS = ("monthly", "annual")


def _interval_args(interval: str) -> dict:
    if interval == "annual":
        return {"interval": "year", "interval_count": 1}
    return {"interval": "month", "interval_count": 1}


def _success_url() -> str:
    base = APP_BASE_URL or ""
    # CHECKOUT_SESSION_ID is replaced by Stripe at redirect-time.
    return f"{base}/settings?stripe_session_id={{CHECKOUT_SESSION_ID}}"


def _cancel_url() -> str:
    base = APP_BASE_URL or ""
    return f"{base}/pricing?stripe_cancelled=1"


# --- Request models ---
class StripeCheckoutRequest(BaseModel):
    tier: str            # pro | team
    interval: str = "monthly"  # monthly | annual


class StripeSyncRequest(BaseModel):
    session_id: str


# --- Helpers ---
async def _ensure_stripe_customer(user: dict) -> str:
    """Return the user's Stripe customer id, creating one if it doesn't exist."""
    cust_id = user.get("stripe_customer_id")
    if cust_id:
        try:
            cust = await stripe.Customer.retrieve_async(cust_id)
            if not getattr(cust, "deleted", False):
                return cust_id
        except stripe.error.InvalidRequestError as exc:
            # "No such customer" — Stripe deleted it or DB is stale. Re-create.
            logger.warning("Stale stripe_customer_id %s for %s: %s",
                           cust_id, user["user_id"], exc)
        except stripe.error.StripeError:
            # Transient (rate limit, network, 5xx). Re-raise so the caller
            # surfaces a clean 502 instead of silently creating duplicate
            # Stripe customers on every retry.
            raise

    cust = await stripe.Customer.create_async(
        email=user.get("email"),
        name=user.get("business_name") or user.get("name"),
        metadata={"user_id": user["user_id"]},
    )
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"stripe_customer_id": cust.id}},
    )
    return cust.id


def _check_stripe_configured():
    if not stripe.api_key:
        raise HTTPException(503, "Stripe is not configured on this server")


async def _activate_from_subscription(user_id: str, sub: dict) -> None:
    """Mirror an active Stripe subscription onto the user document.

    `sub` is a Stripe Subscription object (dict-like). We set the same fields
    the native crypto rail sets so the rest of the app doesn't care which rail
    paid.
    """
    tier = (sub.get("metadata") or {}).get("tier") or "pro"
    interval_md = (sub.get("metadata") or {}).get("interval") or "monthly"
    cpe = sub.get("current_period_end")
    if cpe:
        period_end_iso = iso(datetime.fromtimestamp(cpe, tz=timezone.utc))
    else:
        # Fall back to a sensible default so paywalls don't permanently lock.
        period_end_iso = iso(now_utc() + timedelta(days=31))

    status = sub.get("status") or "active"
    is_active = status in ("active", "trialing")

    update = {
        "stripe_subscription_id": sub.get("id"),
        "stripe_customer_id": sub.get("customer"),
        "subscription_provider": "stripe",
        "subscription_tier": tier if is_active else "free",
        "subscription_interval": interval_md,
        "subscription_status": status,
        "subscription_current_period_end": period_end_iso if is_active else None,
        "subscription_started_at": iso(now_utc()) if is_active else None,
        "subscription_chain": None,  # fiat rail — clear the crypto chain field
    }
    await db.users.update_one({"user_id": user_id}, {"$set": update})


async def _cancel_subscription_on_user(user_id: str, sub: dict) -> None:
    """Sub canceled / deleted upstream — drop the user back to free."""
    await db.users.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "subscription_tier": "free",
                "subscription_status": "canceled",
                "subscription_current_period_end": None,
                "stripe_subscription_id": None,
            }
        },
    )


# --- Routes ---
@router.post("/create-checkout-session")
async def create_checkout_session(
    body: StripeCheckoutRequest, user=Depends(current_user)
):
    """Create a Stripe Hosted Checkout session (subscription mode)."""
    _check_stripe_configured()
    if body.tier not in TIERS:
        raise HTTPException(400, "Invalid tier")
    if body.interval not in INTERVALS:
        raise HTTPException(400, "Invalid interval (monthly|annual)")

    customer_id = await _ensure_stripe_customer(user)

    tier_cfg = TIERS[body.tier]
    amount_usd = float(tier_cfg[body.interval])
    unit_amount = int(round(amount_usd * 100))  # cents

    try:
        session = await stripe.checkout.Session.create_async(
            mode="subscription",
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": "usd",
                        "unit_amount": unit_amount,
                        "recurring": _interval_args(body.interval),
                        "product_data": {
                            "name": f"{tier_cfg['name']} · {body.interval.title()}",
                        },
                    },
                }
            ],
            metadata={
                "user_id": user["user_id"],
                "tier": body.tier,
                "interval": body.interval,
            },
            subscription_data={
                "metadata": {
                    "user_id": user["user_id"],
                    "tier": body.tier,
                    "interval": body.interval,
                },
            },
            allow_promotion_codes=True,
            success_url=_success_url(),
            cancel_url=_cancel_url(),
        )
    except Exception as exc:
        logger.exception("Stripe checkout session create failed")
        raise HTTPException(502, f"Stripe error: {exc}") from exc

    return {
        "session_id": session.id,
        "url": session.url,
        "tier": body.tier,
        "interval": body.interval,
        "amount_usd": amount_usd,
    }


@router.post("/create-portal-session")
async def create_portal_session(user=Depends(current_user)):
    """Generate a Stripe Customer Portal URL so the user can manage their sub."""
    _check_stripe_configured()
    cust_id = user.get("stripe_customer_id")
    if not cust_id:
        raise HTTPException(
            400,
            "No Stripe customer on file. Subscribe via card first to access the portal.",
        )
    try:
        portal = await stripe.billing_portal.Session.create_async(
            customer=cust_id,
            return_url=f"{APP_BASE_URL}/settings" if APP_BASE_URL else None,
        )
    except Exception as exc:
        logger.exception("Stripe portal session create failed")
        raise HTTPException(502, f"Stripe error: {exc}") from exc
    return {"url": portal.url}


@router.post("/sync-checkout")
async def sync_checkout(body: StripeSyncRequest, user=Depends(current_user)):
    """Idempotent post-redirect verifier.

    Frontend lands on /settings?stripe_session_id=cs_... and calls this to
    immediately activate the subscription (webhooks may lag in dev/test). Safe
    to call repeatedly — we just re-read Stripe and re-apply the same patch.
    """
    _check_stripe_configured()
    sid = (body.session_id or "").strip()
    if not sid.startswith("cs_"):
        raise HTTPException(400, "Invalid Stripe session id")
    try:
        session = await stripe.checkout.Session.retrieve_async(
            sid, expand=["subscription"]
        )
    except Exception as exc:
        logger.exception("Stripe session retrieve failed")
        raise HTTPException(502, f"Stripe error: {exc}") from exc

    meta_user = (session.get("metadata") or {}).get("user_id")
    if meta_user and meta_user != user["user_id"]:
        raise HTTPException(403, "Session does not belong to this user")

    sub = session.get("subscription")
    if not sub:
        return {
            "activated": False,
            "payment_status": session.get("payment_status"),
            "status": session.get("status"),
        }
    if isinstance(sub, str):
        sub = await stripe.Subscription.retrieve_async(sub)

    await _activate_from_subscription(user["user_id"], dict(sub))
    return {
        "activated": True,
        "tier": (sub.get("metadata") or {}).get("tier"),
        "subscription_id": sub.get("id"),
        "status": sub.get("status"),
    }


@router.post("/webhook")
async def stripe_webhook(request: Request):
    """Stripe webhook receiver.

    Handles `checkout.session.completed`, `customer.subscription.updated`,
    `customer.subscription.deleted`. Signature verification is mandatory —
    if STRIPE_WEBHOOK_SECRET is unset we fail closed (503) so an attacker
    can't synthesize a `checkout.session.completed` and upgrade themselves
    to a paid tier.
    """
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    if not STRIPE_WEBHOOK_SECRET:
        logger.error("Stripe webhook received but STRIPE_WEBHOOK_SECRET is unset")
        raise HTTPException(503, "Stripe webhook is not configured on this server")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig, STRIPE_WEBHOOK_SECRET
        )
    except Exception as exc:
        logger.warning("Stripe webhook signature failed: %s", exc)
        raise HTTPException(400, "Invalid Stripe signature") from exc

    etype = event.get("type") or ""
    obj = (event.get("data") or {}).get("object") or {}

    try:
        if etype == "checkout.session.completed":
            # Tax Season Pack pre-order (mode=payment, metadata.product=tax_pack)
            if (obj.get("metadata") or {}).get("product") == "tax_pack":
                from routes.tax_pack import apply_paid_preorder_from_webhook
                await apply_paid_preorder_from_webhook(obj)
                return {"received": True, "type": etype}

            meta_user = (obj.get("metadata") or {}).get("user_id")
            sub_id = obj.get("subscription")
            if meta_user and sub_id:
                sub = await stripe.Subscription.retrieve_async(sub_id)
                await _activate_from_subscription(meta_user, dict(sub))

        elif etype in ("customer.subscription.updated",
                       "customer.subscription.created"):
            meta_user = (obj.get("metadata") or {}).get("user_id")
            if not meta_user:
                # Fall back via customer lookup
                cust = obj.get("customer")
                if cust:
                    u = await db.users.find_one(
                        {"stripe_customer_id": cust}, {"user_id": 1, "_id": 0}
                    )
                    meta_user = u and u.get("user_id")
            if meta_user:
                await _activate_from_subscription(meta_user, obj)

        elif etype == "customer.subscription.deleted":
            meta_user = (obj.get("metadata") or {}).get("user_id")
            if not meta_user:
                cust = obj.get("customer")
                if cust:
                    u = await db.users.find_one(
                        {"stripe_customer_id": cust}, {"user_id": 1, "_id": 0}
                    )
                    meta_user = u and u.get("user_id")
            if meta_user:
                await _cancel_subscription_on_user(meta_user, obj)
    except Exception as exc:
        # Always 200 to Stripe so it doesn't endlessly retry on app bugs;
        # we log loudly so we can investigate.
        logger.exception("Stripe webhook handler failed for %s: %s", etype, exc)

    return {"received": True, "type": etype}


@router.get("/status")
async def stripe_status(user=Depends(current_user)):
    """Lightweight rail status — used by Settings to decide which CTA to show."""
    return {
        "configured": bool(stripe.api_key),
        "has_customer": bool(user.get("stripe_customer_id")),
        "provider": user.get("subscription_provider"),
        "subscription_id": user.get("stripe_subscription_id"),
    }
