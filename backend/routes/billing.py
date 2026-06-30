"""Native crypto subscription billing for Quill.

Pro ($12/mo, $120/yr) and Team ($29/mo, $290/yr) subscriptions are paid in
BTC or ETH directly to platform wallets (configured via env). Subscription
activates strictly after 1 BTC / 3 ETH confirmations. Subscription invoices
expire in 1 hour. Crypto amount is locked at invoice creation (CoinGecko
snapshot).
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import timedelta
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from db import db
from deps import current_user
from utils import iso, now_utc

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger("quill.billing")

# --- Platform wallets (where subscription payments land) ---
# Configured via env so each environment uses distinct addresses.
# A chain is considered "live" only when its env var is explicitly set.
# Refusing to fall back to any default ensures we can never silently route
# customer funds to a stale/dev address.
PLATFORM_WALLETS = {
    "eth": os.environ.get("PLATFORM_ETH_ADDRESS") or "",
    "btc": os.environ.get("PLATFORM_BTC_ADDRESS") or "",
}


def _wallet_is_live(chain: str) -> bool:
    """A chain is live if an address is configured in env with a sane format."""
    addr = PLATFORM_WALLETS.get(chain) or ""
    if not addr:
        return False
    if chain == "eth":
        return addr.startswith("0x") and len(addr) == 42
    if chain == "btc":
        return (addr.startswith(("1", "3")) and 26 <= len(addr) <= 35) or (
            addr.startswith("bc1") and 42 <= len(addr) <= 62
        )
    return False


def _enabled_chains() -> list[str]:
    return [c for c in ("eth", "btc") if _wallet_is_live(c)]

# Confirmation thresholds for subscription activation
CONFIRMATIONS_REQUIRED = {"eth": 3, "btc": 1}

# Subscription invoices expire 1 hour after creation; crypto price lock = same
INVOICE_TTL = timedelta(hours=1)

TIERS = {
    "pro":    {"name": "Quill Pro",    "monthly": 12, "annual": 120},
    "team":   {"name": "Quill Team",   "monthly": 29, "annual": 290},
    "studio": {"name": "Quill Studio", "monthly": 99, "annual": 990},
}
INTERVALS = ("monthly", "annual")
FREE_MAX_INVOICES_PER_MONTH = 3

# --- Crypto price oracle (5min fresh cache + stale-cache fallback) ---
# Primary: CoinGecko. Fallback: Coinbase spot price (no auth, very generous limits).
# On any upstream failure we serve the last known good prices (any age) rather
# than 502'ing the user — subscription invoices lock the price at creation time,
# so a slightly stale price is far better than a broken checkout.
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
COINBASE_URL = "https://api.coinbase.com/v2/prices/{pair}/spot"
PRICE_FRESH_SECONDS = 300  # 5 min — well within CoinGecko free-tier limits
_PRICE_CACHE: dict = {"ts": 0.0, "prices": {}}


async def _fetch_coingecko() -> dict[str, float]:
    async with httpx.AsyncClient(timeout=8) as c:
        r = await c.get(
            COINGECKO_URL,
            params={"ids": "bitcoin,ethereum", "vs_currencies": "usd"},
        )
        r.raise_for_status()
        data = r.json()
    return {
        "btc": float(data["bitcoin"]["usd"]),
        "eth": float(data["ethereum"]["usd"]),
    }


async def _fetch_coinbase() -> dict[str, float]:
    out: dict[str, float] = {}
    async with httpx.AsyncClient(timeout=8) as c:
        for sym, pair in (("btc", "BTC-USD"), ("eth", "ETH-USD")):
            r = await c.get(COINBASE_URL.format(pair=pair))
            r.raise_for_status()
            out[sym] = float(r.json()["data"]["amount"])
    return out


async def get_crypto_prices() -> dict[str, float]:
    """Return {'btc': usd_price, 'eth': usd_price}.

    Order of operations:
      1. Serve fresh cache (< 5 min old).
      2. Try CoinGecko, then Coinbase.
      3. On total upstream failure, serve stale cache if we have any.
      4. Only raise if there's no cache at all (first-ever call + both providers down).
    """
    if time.time() - _PRICE_CACHE["ts"] < PRICE_FRESH_SECONDS and _PRICE_CACHE["prices"]:
        return _PRICE_CACHE["prices"]

    for fetcher in (_fetch_coingecko, _fetch_coinbase):
        try:
            prices = await fetcher()
            if prices.get("btc", 0) > 0 and prices.get("eth", 0) > 0:
                _PRICE_CACHE["ts"] = time.time()
                _PRICE_CACHE["prices"] = prices
                return prices
        except Exception as exc:
            logger.warning("Price oracle %s failed: %s", fetcher.__name__, exc)

    # Both providers failed — serve stale cache rather than blocking checkout.
    if _PRICE_CACHE["prices"]:
        logger.warning("Serving stale price cache (age=%ss)",
                       int(time.time() - _PRICE_CACHE["ts"]))
        return _PRICE_CACHE["prices"]
    raise RuntimeError("All price providers unavailable and no cache present")


# --- Request models ---
class SubscribeRequest(BaseModel):
    tier: str
    interval: str = "monthly"
    chain: str  # btc | eth


class SubmitTxRequest(BaseModel):
    tx_hash: str


# --- Helpers ---
async def _expire_old(user_id: Optional[str] = None) -> None:
    """Auto-mark subscription invoices expired once their 1h TTL passes."""
    q: dict = {
        "status": {"$in": ["pending", "detected"]},
        "expires_at_dt": {"$lt": now_utc()},
    }
    if user_id:
        q["user_id"] = user_id
    await db.subscription_invoices.update_many(
        q, {"$set": {"status": "expired"}}
    )


def _public_sub_invoice(doc: Optional[dict]) -> Optional[dict]:
    if not doc:
        return None
    return {
        "sub_invoice_id": doc["sub_invoice_id"],
        "tier": doc["tier"],
        "interval": doc["interval"],
        "amount_usd": doc["amount_usd"],
        "chain": doc["chain"],
        "amount_crypto": doc["amount_crypto"],
        "crypto_price_usd": doc["crypto_price_usd"],
        "pay_to_address": doc["pay_to_address"],
        "status": doc["status"],
        "tx_hash": doc.get("tx_hash"),
        "confirmations": int(doc.get("confirmations") or 0),
        "confirmations_required": CONFIRMATIONS_REQUIRED[doc["chain"]],
        "created_at": doc["created_at"],
        "expires_at": doc["expires_at"],
        "detected_at": doc.get("detected_at"),
        "confirmed_at": doc.get("confirmed_at"),
    }


# --- Routes ---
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
            "price_usd_annual": 120,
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
            "price_usd": 29,
            "price_usd_annual": 290,
            "features": [
                "Everything in Pro",
                "Unlimited collaborators & splits",
                "Team dashboard & roles",
                "Tax export bundle",
            ],
            "max_invoices_per_month": None,
        },
        "studio": {
            "name": "Studio",
            "price_usd": 99,
            "price_usd_annual": 990,
            "features": [
                "Everything in Team",
                "White-glove tax filing — we file your 8949",
                "Priority Patreon + YouTube sync",
                "API access + webhooks",
                "Dedicated wallet monitoring",
                "Private Slack / Discord support channel",
            ],
            "max_invoices_per_month": None,
        },
    }


@router.get("/status")
async def billing_status(user=Depends(current_user)):
    await _expire_old(user["user_id"])
    pending = await db.subscription_invoices.find_one(
        {
            "user_id": user["user_id"],
            "status": {"$in": ["pending", "detected"]},
        },
        sort=[("created_at_dt", -1)],
    )
    return {
        "tier": user.get("subscription_tier") or "free",
        "interval": user.get("subscription_interval") or "monthly",
        "status": user.get("subscription_status"),
        "current_period_end": user.get("subscription_current_period_end"),
        "subscription_chain": user.get("subscription_chain"),
        "limits": {
            "max_invoices_per_month": (
                FREE_MAX_INVOICES_PER_MONTH
                if (user.get("subscription_tier") or "free") == "free"
                else None
            ),
            "watermark": (user.get("subscription_tier") or "free") == "free",
        },
        "platform_wallets": PLATFORM_WALLETS,
        "enabled_chains": _enabled_chains(),
        "confirmations_required": CONFIRMATIONS_REQUIRED,
        "pending_invoice": _public_sub_invoice(pending),
    }


@router.post("/subscribe")
async def create_subscription_invoice(body: SubscribeRequest, user=Depends(current_user)):
    """Generate a fresh crypto subscription invoice (1h TTL, price locked)."""
    if body.tier not in TIERS:
        raise HTTPException(400, "Invalid tier")
    if body.interval not in INTERVALS:
        raise HTTPException(400, "Invalid interval (monthly|annual)")
    if body.chain not in ("btc", "eth"):
        raise HTTPException(400, "Invalid chain (btc|eth)")
    # Refuse any chain that isn't backed by a real (non-placeholder) wallet.
    if not _wallet_is_live(body.chain):
        raise HTTPException(
            400,
            f"{body.chain.upper()} payments are not currently enabled. Please choose another payment method.",
        )

    await _expire_old(user["user_id"])

    # Cancel any prior non-final invoice for this user so only one is active.
    await db.subscription_invoices.update_many(
        {
            "user_id": user["user_id"],
            "status": {"$in": ["pending", "detected"]},
        },
        {"$set": {"status": "expired"}},
    )

    try:
        doc = await create_subscription_invoice_for_user(
            user_id=user["user_id"],
            tier=body.tier,
            interval=body.interval,
            chain=body.chain,
        )
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _public_sub_invoice(doc)


async def create_subscription_invoice_for_user(
    *,
    user_id: str,
    tier: str,
    interval: str,
    chain: str,
    is_renewal: bool = False,
) -> dict:
    """Pure helper that mints a subscription invoice doc and inserts it.

    Used by both the interactive `/subscribe` endpoint and the renewal poller
    that auto-creates invoices N days before a sub expires. Returns the
    inserted doc (with `_id` stripped).
    """
    if tier not in TIERS:
        raise ValueError("Invalid tier")
    if interval not in INTERVALS:
        raise ValueError("Invalid interval")
    if chain not in ("btc", "eth") or not _wallet_is_live(chain):
        raise ValueError(f"{chain.upper()} payments are not currently enabled")

    amount_usd = float(TIERS[tier][interval])
    try:
        prices = await get_crypto_prices()
    except Exception as exc:  # noqa: BLE001 — re-raised below
        raise RuntimeError("Crypto price feed is temporarily unavailable") from exc
    price = prices[chain]
    if price <= 0:
        raise RuntimeError("Crypto price feed returned invalid data")
    decimals = 8 if chain == "btc" else 6
    amount_crypto = round(amount_usd / price, decimals)

    now = now_utc()
    expires = now + INVOICE_TTL
    doc = {
        "sub_invoice_id": f"si_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "tier": tier,
        "interval": interval,
        "amount_usd": amount_usd,
        "chain": chain,
        "amount_crypto": amount_crypto,
        "crypto_price_usd": price,
        "pay_to_address": PLATFORM_WALLETS[chain],
        "status": "pending",
        "tx_hash": None,
        "confirmations": 0,
        "is_renewal": is_renewal,
        "created_at": iso(now),
        "created_at_dt": now,
        "expires_at": iso(expires),
        "expires_at_dt": expires,
    }
    await db.subscription_invoices.insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.get("/subscription-invoice/{sub_invoice_id}")
async def get_sub_invoice(sub_invoice_id: str, user=Depends(current_user)):
    await _expire_old(user["user_id"])
    doc = await db.subscription_invoices.find_one(
        {"sub_invoice_id": sub_invoice_id, "user_id": user["user_id"]},
        {"_id": 0},
    )
    if not doc:
        raise HTTPException(404, "Subscription invoice not found")
    return _public_sub_invoice(doc)


@router.post("/subscription-invoice/{sub_invoice_id}/submit-tx")
async def submit_tx(
    sub_invoice_id: str, body: SubmitTxRequest, user=Depends(current_user)
):
    """Payer submits their broadcast tx hash so Quill can poll confirmations."""
    await _expire_old(user["user_id"])
    doc = await db.subscription_invoices.find_one(
        {"sub_invoice_id": sub_invoice_id, "user_id": user["user_id"]},
        {"_id": 0},
    )
    if not doc:
        raise HTTPException(404, "Subscription invoice not found")
    if doc["status"] in ("expired", "confirmed"):
        raise HTTPException(400, f"Invoice is {doc['status']}")
    tx = (body.tx_hash or "").strip()
    if not tx:
        raise HTTPException(400, "tx_hash required")
    await db.subscription_invoices.update_one(
        {"sub_invoice_id": sub_invoice_id},
        {
            "$set": {
                "tx_hash": tx,
                "status": "detected",
                "detected_at": iso(now_utc()),
            }
        },
    )
    # Immediately attempt verification so the user sees a confirmation count
    # without waiting for the next poll tick.
    from services.sub_poller import verify_sub_invoice_once
    await verify_sub_invoice_once(sub_invoice_id)
    fresh = await db.subscription_invoices.find_one(
        {"sub_invoice_id": sub_invoice_id}, {"_id": 0}
    )
    return _public_sub_invoice(fresh)
