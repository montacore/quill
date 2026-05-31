"""Tests for the crypto auto-verifier (block-explorer poller).

Uses the same sync-driven `asyncio.get_event_loop().run_until_complete` style
as the rest of the Quill test suite. httpx network calls are replaced with
a MockTransport so no real explorer requests are made.
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from motor.motor_asyncio import AsyncIOMotorClient

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

import services.verifier as verifier  # noqa: E402
from services.verifier import detect_chain  # noqa: E402

MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


@pytest.fixture(autouse=True)
def _cleanup_after_test():
    """Remove any test docs this file creates so the live poller doesn't pick them up."""
    yield
    async def _wipe():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        await db.users.delete_many({"user_id": {"$regex": "^TEST_ver_"}})
        await db.invoices.delete_many({"invoice_id": {"$regex": "^inv_test_"}})
        await db.wallet_entries.delete_many({"invoice_id": {"$regex": "^inv_test_"}})
        c.close()
    _run(_wipe())


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# ----------------------- httpx mock helpers -----------------------------
class _PatchedHttpx:
    """Drop-in replacement exposing only what services.verifier uses."""

    def __init__(self, handler):
        self._handler = handler
        self.HTTPError = httpx.HTTPError

    def AsyncClient(self, *args, **kwargs):  # noqa: N802
        kwargs.pop("timeout", None)
        return httpx.AsyncClient(transport=httpx.MockTransport(self._handler), **kwargs)


@pytest.fixture
def patch_httpx(monkeypatch):
    """Return a function that installs a handler-backed mock httpx into verifier."""

    def _install(handler):
        monkeypatch.setattr(verifier, "httpx", _PatchedHttpx(handler))

    return _install


# ---------------------------- chain detection ----------------------------
def test_detect_chain_eth():
    assert detect_chain("0x" + "a" * 40) == "eth"


def test_detect_chain_btc():
    assert detect_chain("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa") == "btc"
    assert detect_chain("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq") == "btc"


def test_detect_chain_sol():
    assert detect_chain("DRpbCBMxVnDK7maPM5tGv6MvB3v1sRMC86PZ8okm21hy") == "sol"


def test_detect_chain_unknown():
    assert detect_chain("") is None
    assert detect_chain("not-an-address") is None


# ---------------------------- BTC verification ---------------------------
def test_verify_btc_confirmed(patch_httpx):
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    patch_httpx(lambda req: httpx.Response(200, json={
        "status": {"confirmed": True, "block_height": 800000},
        "vout": [{"scriptpubkey_address": addr, "value": 10000}],
    }))
    ok, info = _run(verifier.verify_payment("btc", "abc", addr))
    assert ok is True
    assert info["status"] == "confirmed"
    assert info["address_match"] is True


def test_verify_btc_pending(patch_httpx):
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    patch_httpx(lambda req: httpx.Response(200, json={
        "status": {"confirmed": False},
        "vout": [{"scriptpubkey_address": addr, "value": 10000}],
    }))
    ok, info = _run(verifier.verify_payment("btc", "abc", addr))
    assert ok is False
    assert info["status"] == "mempool"


def test_verify_btc_wrong_recipient(patch_httpx):
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    patch_httpx(lambda req: httpx.Response(200, json={
        "status": {"confirmed": True},
        "vout": [{"scriptpubkey_address": "bc1qotheraddr0000000000000000000000xxxxx0a", "value": 10000}],
    }))
    ok, info = _run(verifier.verify_payment("btc", "abc", addr))
    assert ok is False
    assert info["address_match"] is False


def test_verify_btc_404(patch_httpx):
    patch_httpx(lambda req: httpx.Response(404, text="not found"))
    ok, info = _run(verifier.verify_payment("btc", "missing", "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"))
    assert ok is False
    assert info["status"] == "not_found"


# ---------------------------- ETH verification ---------------------------
def _eth_handler(to_addr=None, receipt=None):
    def handler(req: httpx.Request) -> httpx.Response:
        params = dict(req.url.params)
        if params.get("action") == "eth_getTransactionByHash":
            if to_addr is None:
                return httpx.Response(200, json={"result": None})
            return httpx.Response(200, json={"result": {"to": to_addr, "value": "0x1"}})
        if params.get("action") == "eth_getTransactionReceipt":
            return httpx.Response(200, json={"result": receipt})
        return httpx.Response(404)

    return handler


def test_verify_eth_confirmed(patch_httpx):
    addr = "0x" + "a" * 40
    patch_httpx(_eth_handler(to_addr=addr, receipt={"blockNumber": "0x10", "status": "0x1"}))
    ok, info = _run(verifier.verify_payment("eth", "0x" + "b" * 64, addr))
    assert ok is True
    assert info["address_match"] is True


def test_verify_eth_pending(patch_httpx):
    addr = "0x" + "a" * 40
    patch_httpx(_eth_handler(to_addr=addr, receipt=None))
    ok, info = _run(verifier.verify_payment("eth", "0x" + "b" * 64, addr))
    assert ok is False
    assert info["status"] == "pending"


def test_verify_eth_not_broadcast(patch_httpx):
    addr = "0x" + "a" * 40
    patch_httpx(_eth_handler(to_addr=None))
    ok, info = _run(verifier.verify_payment("eth", "0xnope", addr))
    assert ok is False
    assert info["status"] == "not_found"


def test_verify_eth_reverted(patch_httpx):
    addr = "0x" + "a" * 40
    patch_httpx(_eth_handler(to_addr=addr, receipt={"blockNumber": "0x10", "status": "0x0"}))
    ok, info = _run(verifier.verify_payment("eth", "0x" + "b" * 64, addr))
    assert ok is False
    assert info["status"] == "pending"


# ---------------------------- SOL verification ---------------------------
def test_verify_sol_confirmed(patch_httpx):
    addr = "DRpbCBMxVnDK7maPM5tGv6MvB3v1sRMC86PZ8okm21hy"
    patch_httpx(lambda req: httpx.Response(200, json={
        "result": {
            "meta": {"err": None},
            "transaction": {"message": {"accountKeys": [{"pubkey": addr}, {"pubkey": "Other"}]}},
        }
    }))
    ok, info = _run(verifier.verify_payment("sol", "sig", addr))
    assert ok is True


def test_verify_sol_not_found(patch_httpx):
    patch_httpx(lambda req: httpx.Response(200, json={"result": None}))
    ok, info = _run(verifier.verify_payment("sol", "sig", "DRpbCBMxVnDK7maPM5tGv6MvB3v1sRMC86PZ8okm21hy"))
    assert ok is False
    assert info["status"] == "not_found"


def test_verify_unsupported_chain():
    ok, info = _run(verifier.verify_payment("doge", "abc", "anywhere"))  # type: ignore[arg-type]
    assert ok is False
    assert info["status"] == "unsupported_chain"


def test_verify_explorer_error(patch_httpx):
    def handler(req):
        raise httpx.ConnectError("boom", request=req)

    patch_httpx(handler)
    ok, info = _run(verifier.verify_payment("btc", "abc", "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"))
    assert ok is False
    assert info["status"] == "explorer_error"


# ----------------------- invoice-level orchestrator ----------------------
async def _seed_invoice(addr, status="pending_confirmation", tx_hash="abc123"):
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    uid = f"TEST_ver_{uuid.uuid4().hex[:10]}"
    iid = f"inv_test_{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({
        "user_id": uid,
        "email": f"{uid}@example.com",
        "name": "Verifier Tester",
        "crypto_address": addr,
        "subscription_tier": "free",
        "default_currency": "USD",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.invoices.insert_one({
        "invoice_id": iid,
        "user_id": uid,
        "number": "INV-TEST-0001",
        "client_name": "Client",
        "client_email": "client@example.com",
        "items": [{"description": "Work", "quantity": 1, "unit_price": 100.0}],
        "currency": "USD",
        "tax_percent": 0,
        "subtotal": 100.0,
        "tax_amount": 0.0,
        "total": 100.0,
        "status": status,
        "payment_tx_hash": tx_hash,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    c.close()
    return uid, iid


def test_poller_marks_paid_on_confirmation(patch_httpx):
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    uid, iid = _run(_seed_invoice(addr))

    patch_httpx(lambda req: httpx.Response(200, json={
        "status": {"confirmed": True},
        "vout": [{"scriptpubkey_address": addr, "value": 10000}],
    }))

    from services.poller import verify_invoice_once
    result = _run(verify_invoice_once(iid))
    assert result["ok"] is True
    assert result["reason"] == "verified"

    async def _check():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        inv = await db.invoices.find_one({"invoice_id": iid}, {"_id": 0})
        we = await db.wallet_entries.find_one({"invoice_id": iid}, {"_id": 0})
        c.close()
        return inv, we

    inv, we = _run(_check())
    assert inv["status"] == "paid"
    assert inv["paid_at"] is not None
    assert we is not None
    assert we["type"] == "credit"


def test_poller_keeps_pending_on_unconfirmed(patch_httpx):
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    uid, iid = _run(_seed_invoice(addr))
    patch_httpx(lambda req: httpx.Response(200, json={
        "status": {"confirmed": False},
        "vout": [{"scriptpubkey_address": addr, "value": 10000}],
    }))

    from services.poller import verify_invoice_once
    result = _run(verify_invoice_once(iid))
    assert result["ok"] is False
    assert result["reason"] == "not_confirmed"

    async def _fetch():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        inv = await db.invoices.find_one({"invoice_id": iid}, {"_id": 0})
        c.close()
        return inv

    inv = _run(_fetch())
    assert inv["status"] == "pending_confirmation"
    assert inv["last_verification"]["status"] == "mempool"


def test_poller_skips_missing_tx_hash():
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    uid, iid = _run(_seed_invoice(addr, tx_hash=""))
    from services.poller import verify_invoice_once
    result = _run(verify_invoice_once(iid))
    assert result["ok"] is False
    assert result["reason"] == "missing_tx_hash"


def test_poller_returns_already_paid_for_paid_invoice():
    addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    uid, iid = _run(_seed_invoice(addr, status="paid"))
    from services.poller import verify_invoice_once
    result = _run(verify_invoice_once(iid))
    assert result["ok"] is True
    assert result["reason"] == "already_paid"


def test_poller_unknown_chain_address():
    uid, iid = _run(_seed_invoice("not-a-valid-address"))
    from services.poller import verify_invoice_once
    result = _run(verify_invoice_once(iid))
    assert result["ok"] is False
    assert result["reason"] == "unknown_chain"
