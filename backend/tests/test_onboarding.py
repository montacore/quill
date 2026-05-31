"""E2E tests for P1 onboarding checklist feature.

Coverage:
- GET /api/dashboard returns `onboarding` with the expected shape
- add_wallet step only true when user.crypto_address is set
- send_invoice step true when any invoice is sent/paid/overdue
- get_paid step true when any invoice has status == paid
- complete=true only when all 3 steps are done
- POST /api/dashboard/onboarding/dismiss flips the flag (idempotent)
- After dismiss, GET /api/dashboard returns onboarding.dismissed=true
"""
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME", "test_database")


@pytest.fixture(scope="module")
def mongo():
    client = MongoClient(MONGO_URL)
    yield client[DB_NAME]
    client.close()


def _seed_user(mongo, *, crypto_address=None, onboarding_dismissed=False):
    """Insert an ephemeral user + session_token. Returns (user_id, token)."""
    user_id = f"TEST_ob_{uuid.uuid4().hex[:8]}"
    token = f"test_session_{uuid.uuid4().hex}"
    mongo.users.insert_one({
        "user_id": user_id,
        "email": f"{user_id}@example.com",
        "name": "Onboarding Tester",
        "business_name": "Test Studio",
        "country": "US",
        "kyc_status": "verified",
        "default_currency": "USD",
        "crypto_address": crypto_address,
        "onboarding_dismissed": onboarding_dismissed,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    mongo.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
    })
    return user_id, token


def _seed_invoice(mongo, user_id, status):
    inv_id = f"TEST_inv_{uuid.uuid4().hex[:8]}"
    mongo.invoices.insert_one({
        "invoice_id": inv_id,
        "user_id": user_id,
        "number": f"INV-{inv_id[-4:]}",
        "client_name": "Acme",
        "client_email": "a@b.co",
        "items": [{"description": "Work", "quantity": 1, "unit_price": 100}],
        "currency": "USD",
        "tax_percent": 0,
        "subtotal": 100, "tax_amount": 0, "total": 100,
        "status": status,
        "paid_at": datetime.now(timezone.utc).isoformat() if status == "paid" else None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return inv_id


def _cleanup(mongo, user_id):
    mongo.users.delete_many({"user_id": user_id})
    mongo.user_sessions.delete_many({"user_id": user_id})
    mongo.invoices.delete_many({"user_id": user_id})


def _headers(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ============================================================
# Onboarding shape
# ============================================================
class TestOnboardingShape:
    def test_dashboard_returns_onboarding_object(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            r = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20)
            assert r.status_code == 200, r.text
            data = r.json()
            assert "onboarding" in data
            ob = data["onboarding"]
            assert set(ob.keys()) == {"dismissed", "steps", "complete"}
            assert set(ob["steps"].keys()) == {"add_wallet", "send_invoice", "get_paid"}
            assert all(isinstance(v, bool) for v in ob["steps"].values())
            assert isinstance(ob["dismissed"], bool)
            assert isinstance(ob["complete"], bool)
        finally:
            _cleanup(mongo, user_id)

    def test_empty_user_all_false(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            r = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20)
            ob = r.json()["onboarding"]
            assert ob == {
                "dismissed": False,
                "steps": {"add_wallet": False, "send_invoice": False, "get_paid": False},
                "complete": False,
            }
        finally:
            _cleanup(mongo, user_id)


# ============================================================
# Step truth tables
# ============================================================
class TestSteps:
    def test_add_wallet_true_only_when_crypto_address_set(self, mongo):
        user_id, token = _seed_user(mongo, crypto_address="0x" + "a" * 40)
        try:
            r = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20)
            assert r.json()["onboarding"]["steps"]["add_wallet"] is True
        finally:
            _cleanup(mongo, user_id)

    def test_add_wallet_false_when_empty_string(self, mongo):
        # Edge case: crypto_address = "" should be falsy
        user_id, token = _seed_user(mongo, crypto_address="")
        try:
            r = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20)
            assert r.json()["onboarding"]["steps"]["add_wallet"] is False
        finally:
            _cleanup(mongo, user_id)

    def test_send_invoice_true_when_sent(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            _seed_invoice(mongo, user_id, "sent")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["steps"]["send_invoice"] is True
            assert ob["steps"]["get_paid"] is False
        finally:
            _cleanup(mongo, user_id)

    def test_send_invoice_false_on_draft_only(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            _seed_invoice(mongo, user_id, "draft")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["steps"]["send_invoice"] is False
        finally:
            _cleanup(mongo, user_id)

    def test_send_invoice_true_on_overdue(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            _seed_invoice(mongo, user_id, "overdue")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["steps"]["send_invoice"] is True
        finally:
            _cleanup(mongo, user_id)

    def test_get_paid_true_only_on_paid(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            _seed_invoice(mongo, user_id, "paid")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["steps"]["send_invoice"] is True
            assert ob["steps"]["get_paid"] is True
        finally:
            _cleanup(mongo, user_id)

    def test_complete_true_when_all_three(self, mongo):
        user_id, token = _seed_user(mongo, crypto_address="0x" + "c" * 40)
        try:
            _seed_invoice(mongo, user_id, "sent")
            _seed_invoice(mongo, user_id, "paid")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["steps"] == {"add_wallet": True, "send_invoice": True, "get_paid": True}
            assert ob["complete"] is True
        finally:
            _cleanup(mongo, user_id)

    def test_complete_false_when_only_two_done(self, mongo):
        user_id, token = _seed_user(mongo, crypto_address="0x" + "d" * 40)
        try:
            _seed_invoice(mongo, user_id, "sent")  # send_invoice ok, get_paid still false
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["complete"] is False
        finally:
            _cleanup(mongo, user_id)


# ============================================================
# Dismiss endpoint
# ============================================================
class TestDismiss:
    def test_dismiss_requires_auth(self):
        r = requests.post(f"{BASE_URL}/api/dashboard/onboarding/dismiss", timeout=20)
        assert r.status_code in (401, 403)

    def test_dismiss_returns_ok_and_persists(self, mongo):
        user_id, token = _seed_user(mongo)
        try:
            r = requests.post(
                f"{BASE_URL}/api/dashboard/onboarding/dismiss",
                headers=_headers(token), timeout=20,
            )
            assert r.status_code == 200, r.text
            assert r.json() == {"ok": True}

            # GET again — onboarding.dismissed should be True
            r2 = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20)
            assert r2.json()["onboarding"]["dismissed"] is True

            # Persisted on user doc
            u = mongo.users.find_one({"user_id": user_id}, {"_id": 0})
            assert u["onboarding_dismissed"] is True
        finally:
            _cleanup(mongo, user_id)

    def test_dismiss_is_idempotent(self, mongo):
        user_id, token = _seed_user(mongo, onboarding_dismissed=True)
        try:
            r = requests.post(
                f"{BASE_URL}/api/dashboard/onboarding/dismiss",
                headers=_headers(token), timeout=20,
            )
            assert r.status_code == 200
            assert r.json() == {"ok": True}
        finally:
            _cleanup(mongo, user_id)

    def test_dismissed_steps_still_computed(self, mongo):
        """Even when dismissed, steps still reflect real state (for re-open UX)."""
        user_id, token = _seed_user(mongo, crypto_address="0x" + "e" * 40, onboarding_dismissed=True)
        try:
            _seed_invoice(mongo, user_id, "paid")
            ob = requests.get(f"{BASE_URL}/api/dashboard", headers=_headers(token), timeout=20).json()["onboarding"]
            assert ob["dismissed"] is True
            assert ob["steps"]["add_wallet"] is True
            assert ob["steps"]["get_paid"] is True
        finally:
            _cleanup(mongo, user_id)
