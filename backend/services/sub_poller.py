"""Background poller for native crypto subscription invoices.

Walks `subscription_invoices` with status='detected' and a tx_hash, hits
the relevant block explorer for live confirmation counts, and once the
threshold is reached (1 BTC / 3 ETH) flips the user's `subscription_tier`
to pro/team. Also:
  - auto-expires stale invoices (TTL = 1h);
  - auto-creates renewal invoices N days before a sub's period ends;
  - downgrades users whose `subscription_current_period_end` has lapsed
    with no successful renewal.
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from db import db
from services.verifier import verify_payment
from utils import iso, now_utc

logger = logging.getLogger("quill.sub_poller")

POLL_INTERVAL_SECONDS = int(os.environ.get("CRYPTO_POLL_INTERVAL_SECONDS", "60"))
POLL_BATCH_SIZE = 25

# Open a renewal invoice this many days before period_end so the customer
# has time to top up their wallet and broadcast the tx.
RENEWAL_LEAD_DAYS = int(os.environ.get("SUB_RENEWAL_LEAD_DAYS", "7"))

CONFIRMATIONS_REQUIRED = {"eth": 3, "btc": 1}

PERIOD_DELTA = {
    "monthly": timedelta(days=30),
    "annual": timedelta(days=365),
}


def _parse_iso(s) -> datetime | None:
    if not s:
        return None
    if isinstance(s, datetime):
        return s if s.tzinfo else s.replace(tzinfo=timezone.utc)
    try:
        # tolerate both "...Z" and "+00:00"
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None


async def _apply_subscription(doc: dict) -> None:
    """Promote user — or extend the period for a renewal."""
    now = now_utc()
    period_delta = PERIOD_DELTA.get(doc["interval"], PERIOD_DELTA["monthly"])

    user = await db.users.find_one(
        {"user_id": doc["user_id"]},
        {"_id": 0, "subscription_current_period_end": 1, "subscription_tier": 1},
    ) or {}

    base = _parse_iso(user.get("subscription_current_period_end"))
    if doc.get("is_renewal") and base and base > now:
        # Extend existing window instead of replacing it (no lost days).
        period_end = base + period_delta
    else:
        period_end = now + period_delta

    await db.users.update_one(
        {"user_id": doc["user_id"]},
        {
            "$set": {
                "subscription_tier": doc["tier"],
                "subscription_interval": doc["interval"],
                "subscription_status": "active",
                "subscription_chain": doc["chain"],
                "subscription_current_period_end": iso(period_end),
                "subscription_current_period_end_dt": period_end,
                "subscription_started_at": iso(now),
            }
        },
    )
    logger.info(
        "subscription %s user=%s tier=%s interval=%s chain=%s -> %s",
        "renewed" if doc.get("is_renewal") else "activated",
        doc["user_id"], doc["tier"], doc["interval"], doc["chain"],
        iso(period_end),
    )


async def _expire_stale() -> int:
    """Mark sub invoices past their 1h TTL as expired."""
    res = await db.subscription_invoices.update_many(
        {
            "status": {"$in": ["pending", "detected"]},
            "expires_at_dt": {"$lt": now_utc()},
        },
        {"$set": {"status": "expired"}},
    )
    return res.modified_count or 0


async def verify_sub_invoice_once(sub_invoice_id: str) -> dict:
    doc = await db.subscription_invoices.find_one(
        {"sub_invoice_id": sub_invoice_id}, {"_id": 0}
    )
    if not doc:
        return {"ok": False, "reason": "not_found"}
    if doc["status"] in ("expired", "confirmed"):
        return {"ok": True, "reason": "final", "status": doc["status"]}
    # Expire if past TTL
    expires_at = doc.get("expires_at_dt")
    if isinstance(expires_at, datetime):
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now_utc():
            await db.subscription_invoices.update_one(
                {"sub_invoice_id": sub_invoice_id},
                {"$set": {"status": "expired"}},
            )
            return {"ok": False, "reason": "expired"}
    tx_hash = (doc.get("tx_hash") or "").strip()
    if not tx_hash:
        return {"ok": False, "reason": "missing_tx_hash"}

    chain = doc["chain"]
    address = doc["pay_to_address"]
    ok, info = await verify_payment(chain, tx_hash, address)
    confs = int(info.get("confirmations") or 0)
    threshold = CONFIRMATIONS_REQUIRED[chain]
    update: dict = {
        "confirmations": confs,
        "last_verification": {**info, "checked_at": iso(now_utc())},
    }
    if ok and confs >= threshold:
        update["status"] = "confirmed"
        update["confirmed_at"] = iso(now_utc())
    elif info.get("address_match") is False and info.get("status") not in ("not_found", "explorer_error"):
        # tx exists but pays a different address — mark expired so user must retry.
        update["status"] = "expired"
    await db.subscription_invoices.update_one(
        {"sub_invoice_id": sub_invoice_id}, {"$set": update}
    )
    if update.get("status") == "confirmed":
        fresh = await db.subscription_invoices.find_one(
            {"sub_invoice_id": sub_invoice_id}, {"_id": 0}
        )
        if fresh:
            await _apply_subscription(fresh)
        return {"ok": True, "reason": "confirmed", "confirmations": confs}
    return {"ok": False, "reason": "pending", "confirmations": confs, "info": info}


async def _scan_renewals_due() -> int:
    """For each active sub whose period_end is within RENEWAL_LEAD_DAYS,
    auto-mint a renewal invoice (idempotent: skipped if an open one exists).

    Sends a renewal email if `services.emails.send_renewal_email` is available
    — kept best-effort: a missing email helper never blocks the renewal.
    """
    now = now_utc()
    lead = now + timedelta(days=RENEWAL_LEAD_DAYS)
    minted = 0

    cursor = db.users.find(
        {
            "subscription_tier": {"$in": ["pro", "team", "studio"]},
            "subscription_status": "active",
            "subscription_current_period_end_dt": {"$gt": now, "$lte": lead},
        },
        {"_id": 0, "user_id": 1, "email": 1, "subscription_tier": 1,
         "subscription_interval": 1, "subscription_chain": 1,
         "subscription_current_period_end": 1},
    )

    # Lazy-import to avoid a circular dep (billing.py -> sub_poller indirectly).
    from routes.billing import create_subscription_invoice_for_user

    async for u in cursor:
        # Skip if a non-final renewal already exists for this user.
        existing = await db.subscription_invoices.find_one(
            {
                "user_id": u["user_id"],
                "is_renewal": True,
                "status": {"$in": ["pending", "detected"]},
            },
            {"_id": 0, "sub_invoice_id": 1},
        )
        if existing:
            continue
        try:
            inv = await create_subscription_invoice_for_user(
                user_id=u["user_id"],
                tier=u["subscription_tier"],
                interval=u.get("subscription_interval", "monthly"),
                chain=u.get("subscription_chain", "eth"),
                is_renewal=True,
            )
            minted += 1
            logger.info(
                "renewal invoice minted user=%s sub_invoice_id=%s",
                u["user_id"], inv.get("sub_invoice_id"),
            )
            # Best-effort renewal email — never break the loop on failure.
            email = u.get("email")
            if email:
                try:
                    from services import email as email_svc  # noqa: WPS433
                    sender = getattr(email_svc, "send_renewal_email", None)
                    if sender:
                        await sender(email, inv)
                except Exception:  # noqa: BLE001
                    logger.exception("renewal email failed user=%s", u["user_id"])
        except Exception:  # noqa: BLE001
            logger.exception("renewal mint failed user=%s", u["user_id"])
    return minted


async def _scan_expirations() -> int:
    """Downgrade subs whose period_end has passed without a paid renewal."""
    now = now_utc()
    res = await db.users.update_many(
        {
            "subscription_tier": {"$in": ["pro", "team", "studio"]},
            "subscription_status": "active",
            "subscription_current_period_end_dt": {"$lt": now},
        },
        {
            "$set": {
                "subscription_tier": "free",
                "subscription_status": "lapsed",
                "subscription_lapsed_at": iso(now),
            },
        },
    )
    if res.modified_count:
        logger.info("subscriptions lapsed -> free count=%s", res.modified_count)
    return res.modified_count or 0


async def _scan_once() -> int:
    await _expire_stale()
    await _scan_renewals_due()
    await _scan_expirations()
    cursor = db.subscription_invoices.find(
        {
            "status": "detected",
            "tx_hash": {"$nin": [None, ""]},
        },
        {"_id": 0, "sub_invoice_id": 1},
    ).limit(POLL_BATCH_SIZE)
    ids = [d["sub_invoice_id"] async for d in cursor]
    if not ids:
        return 0
    results = await asyncio.gather(
        *(verify_sub_invoice_once(i) for i in ids),
        return_exceptions=True,
    )
    confirmed = sum(
        1 for r in results
        if isinstance(r, dict) and r.get("ok") and r.get("reason") == "confirmed"
    )
    logger.info("sub_poller scanned=%d confirmed=%d", len(ids), confirmed)
    return confirmed


async def sub_poller_loop():
    logger.info("subscription poller started — interval=%ss", POLL_INTERVAL_SECONDS)
    while True:
        try:
            await _scan_once()
        except Exception:  # pragma: no cover — defensive top-level guard
            logger.exception("sub_poller iteration failed")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
