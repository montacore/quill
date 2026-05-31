"""E2E live API tests for POST /api/invoices/{invoice_id}/verify-onchain.

Hits the real preview backend (REACT_APP_BACKEND_URL) and seeds an
authenticated user directly in MongoDB. Real explorer mocking is not
done here — we assert the structured failure path (not_confirmed /
explorer_error / missing_tx_hash) on a fake tx hash plus the 404 on
non-owner/non-existent invoices.
"""
from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


@pytest.fixture(scope="module")
def mongo():
    c = MongoClient(MONGO_URL)
    yield c[DB_NAME]
    c.close()


def _seed_user(mongo, crypto_address: str | None = None) -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:10]
    user_id = f"TEST_vonc_{suffix}"
    token = f"TEST_tok_vonc_{suffix}"
    mongo.users.insert_one({
        "user_id": user_id,
        "email": f"{user_id}@example.com",
        "name": "Verify-Onchain Tester",
        "business_name": "Test Studio",
        "country": "US",
        "default_currency": "USD",
        "subscription_tier": "pro",
        "kyc_status": "verified",
        "crypto_address": crypto_address or "0x" + "a" * 40,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    mongo.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
    })
    return user_id, token


def _cleanup(mongo, user_id: str):
    mongo.users.delete_many({"user_id": user_id})
    mongo.user_sessions.delete_many({"user_id": user_id})
    mongo.invoices.delete_many({"user_id": user_id})
    mongo.wallet_entries.delete_many({"user_id": user_id})


def _headers(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _create_invoice(token: str) -> dict:
    r = requests.post(
        f"{BASE_URL}/api/invoices",
        headers=_headers(token),
        json={
            "client_name": "Acme",
            "client_email": "billing@acme.com",
            "items": [{"description": "Sponsorship", "quantity": 1, "unit_price": 100}],
        },
        timeout=15,
    )
    assert r.status_code == 200, r.text
    return r.json()


# --------------------------------- tests ---------------------------------
class TestVerifyOnchainEndpoint:
    def test_requires_auth(self, mongo):
        r = requests.post(f"{BASE_URL}/api/invoices/anything/verify-onchain", timeout=10)
        assert r.status_code in (401, 403)

    def test_non_existent_invoice_returns_404(self, mongo):
        uid, tok = _seed_user(mongo)
        try:
            r = requests.post(
                f"{BASE_URL}/api/invoices/does-not-exist-xyz/verify-onchain",
                headers=_headers(tok),
                timeout=10,
            )
            assert r.status_code == 404
        finally:
            _cleanup(mongo, uid)

    def test_other_users_invoice_returns_404(self, mongo):
        uid_a, tok_a = _seed_user(mongo)
        uid_b, tok_b = _seed_user(mongo)
        try:
            inv = _create_invoice(tok_a)
            r = requests.post(
                f"{BASE_URL}/api/invoices/{inv['invoice_id']}/verify-onchain",
                headers=_headers(tok_b),
                timeout=10,
            )
            assert r.status_code == 404
        finally:
            _cleanup(mongo, uid_a)
            _cleanup(mongo, uid_b)

    def test_missing_tx_hash_reason(self, mongo):
        uid, tok = _seed_user(mongo)
        try:
            inv = _create_invoice(tok)
            r = requests.post(
                f"{BASE_URL}/api/invoices/{inv['invoice_id']}/verify-onchain",
                headers=_headers(tok),
                timeout=15,
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["ok"] is False
            assert body["reason"] == "missing_tx_hash"
        finally:
            _cleanup(mongo, uid)

    def test_fake_tx_hash_returns_not_confirmed_or_explorer_error(self, mongo):
        # Use an ETH address (fast explorer path); fake tx hash.
        uid, tok = _seed_user(mongo, crypto_address="0x" + "b" * 40)
        try:
            inv = _create_invoice(tok)
            iid = inv["invoice_id"]

            # mark-sent via public endpoint with a fake tx hash
            r = requests.post(
                f"{BASE_URL}/api/public/invoices/{iid}/mark-sent",
                json={"tx_hash": "0x" + "0" * 64},
                timeout=10,
            )
            assert r.status_code == 200, r.text

            # now verify-onchain — should fail gracefully
            r = requests.post(
                f"{BASE_URL}/api/invoices/{iid}/verify-onchain",
                headers=_headers(tok),
                timeout=30,
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["ok"] is False
            assert body["reason"] in ("not_confirmed", "explorer_error", "unknown_chain")
            # Invoice must still be pending_confirmation
            time.sleep(0.5)
            inv_after = requests.get(
                f"{BASE_URL}/api/invoices/{iid}", headers=_headers(tok), timeout=10
            ).json()
            assert inv_after["status"] == "pending_confirmation"
        finally:
            _cleanup(mongo, uid)

    def test_already_paid_invoice_short_circuits(self, mongo):
        uid, tok = _seed_user(mongo)
        try:
            inv = _create_invoice(tok)
            iid = inv["invoice_id"]
            # Manually flip to paid via direct mongo (simulating prior confirmation)
            mongo.invoices.update_one(
                {"invoice_id": iid},
                {"$set": {"status": "paid", "paid_at": datetime.now(timezone.utc).isoformat()}},
            )
            r = requests.post(
                f"{BASE_URL}/api/invoices/{iid}/verify-onchain",
                headers=_headers(tok),
                timeout=15,
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["ok"] is True
            assert body["reason"] == "already_paid"
        finally:
            _cleanup(mongo, uid)


class TestConfirmPaymentRegression:
    """Existing manual fallback creator action must still work."""

    def test_confirm_payment_still_works(self, mongo):
        uid, tok = _seed_user(mongo)
        try:
            inv = _create_invoice(tok)
            iid = inv["invoice_id"]
            r = requests.post(
                f"{BASE_URL}/api/invoices/{iid}/confirm-payment",
                headers=_headers(tok),
                timeout=15,
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["ok"] is True
            assert body["status"] == "paid"
            # verify persisted
            got = requests.get(
                f"{BASE_URL}/api/invoices/{iid}", headers=_headers(tok), timeout=10
            ).json()
            assert got["status"] == "paid"
        finally:
            _cleanup(mongo, uid)


class TestPublicMarkSentRegression:
    """Public mark-sent must still flip pending_payment -> pending_confirmation."""

    def test_mark_sent_sets_pending_confirmation(self, mongo):
        uid, tok = _seed_user(mongo)
        try:
            inv = _create_invoice(tok)
            iid = inv["invoice_id"]
            r = requests.post(
                f"{BASE_URL}/api/public/invoices/{iid}/mark-sent",
                json={"tx_hash": "deadbeef" + "00" * 28},
                timeout=10,
            )
            assert r.status_code == 200, r.text
            got = requests.get(
                f"{BASE_URL}/api/invoices/{iid}", headers=_headers(tok), timeout=10
            ).json()
            assert got["status"] == "pending_confirmation"
            assert got["payment_tx_hash"] == "deadbeef" + "00" * 28
        finally:
            _cleanup(mongo, uid)
