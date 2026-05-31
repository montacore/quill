"""Background poller for native crypto subscription invoices.

Walks `subscription_invoices` with status='detected' and a tx_hash, hits
the relevant block explorer for live confirmation counts, and once the
threshold is reached (1 BTC / 3 ETH) flips the user's `subscription_tier`
to pro/team. Also auto-expires stale invoices (TTL = 1h).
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

CONFIRMATIONS_REQUIRED = {"eth": 3, "btc": 1}

PERIOD_DELTA = {
    "monthly": timedelta(days=30),
    "annual": timedelta(days=365),
}


async def _apply_subscription(doc: dict) -> None:
    """Promote user to the paid tier referenced by this confirmed invoice."""
    now = now_utc()
    period_end = now + PERIOD_DELTA.get(doc["interval"], PERIOD_DELTA["monthly"])
    await db.users.update_one(
        {"user_id": doc["user_id"]},
        {
            "$set": {
                "subscription_tier": doc["tier"],
                "subscription_interval": doc["interval"],
                "subscription_status": "active",
                "subscription_chain": doc["chain"],
                "subscription_current_period_end": iso(period_end),
                "subscription_started_at": iso(now),
            }
        },
    )
    logger.info(
        "subscription activated user=%s tier=%s interval=%s chain=%s",
        doc["user_id"], doc["tier"], doc["interval"], doc["chain"],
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


async def _scan_once() -> int:
    await _expire_stale()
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
