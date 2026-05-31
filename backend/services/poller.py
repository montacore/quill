"""Background poller that auto-confirms crypto invoice payments.

Runs as a single asyncio task spawned at FastAPI startup. Every
`POLL_INTERVAL_SECONDS` it scans `pending_confirmation` invoices that have a
`payment_tx_hash`, hits the relevant block explorer (see services.verifier),
and on confirmation calls `apply_paid_invoice` (which writes the wallet
credit, splits, and sends the creator email).
"""
from __future__ import annotations

import asyncio
import logging
import os

from db import db
from services.invoice_engine import apply_paid_invoice
from services.verifier import detect_chain, verify_payment
from utils import iso, now_utc

logger = logging.getLogger("quill.poller")

POLL_INTERVAL_SECONDS = int(os.environ.get("CRYPTO_POLL_INTERVAL_SECONDS", "60"))
POLL_BATCH_SIZE = 25


async def verify_invoice_once(invoice_id: str) -> dict:
    """Manually run verification on one invoice (used by tests + admin endpoint)."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        return {"ok": False, "reason": "not_found"}
    if inv.get("status") == "paid":
        return {"ok": True, "reason": "already_paid"}
    tx_hash = (inv.get("payment_tx_hash") or "").strip()
    if not tx_hash:
        return {"ok": False, "reason": "missing_tx_hash"}
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    address = (creator or {}).get("crypto_address") or ""
    chain = detect_chain(address)
    if not chain:
        return {"ok": False, "reason": "unknown_chain", "address": address}
    ok, info = await verify_payment(chain, tx_hash, address)
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"last_verification": {**info, "checked_at": iso(now_utc())}}},
    )
    if ok:
        await apply_paid_invoice(invoice_id)
        logger.info("auto-verified invoice=%s chain=%s tx=%s", invoice_id, chain, tx_hash)
        return {"ok": True, "reason": "verified", "info": info}
    return {"ok": False, "reason": "not_confirmed", "info": info}


async def _scan_once():
    cursor = db.invoices.find(
        {"status": "pending_confirmation", "payment_tx_hash": {"$nin": [None, ""]}},
        {"_id": 0, "invoice_id": 1},
    ).limit(POLL_BATCH_SIZE)
    invoice_ids = [doc["invoice_id"] async for doc in cursor]
    if not invoice_ids:
        return 0
    results = await asyncio.gather(
        *(verify_invoice_once(iid) for iid in invoice_ids),
        return_exceptions=True,
    )
    confirmed = sum(1 for r in results if isinstance(r, dict) and r.get("ok") and r.get("reason") == "verified")
    logger.info("poller scanned=%d confirmed=%d", len(invoice_ids), confirmed)
    return confirmed


async def poller_loop():
    logger.info("crypto poller started — interval=%ss", POLL_INTERVAL_SECONDS)
    while True:
        try:
            await _scan_once()
        except Exception:  # pragma: no cover — defensive top-level guard
            logger.exception("poller iteration failed")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
