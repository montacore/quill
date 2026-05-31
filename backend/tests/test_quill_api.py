"""End-to-end backend tests for Quill API (post modular refactor).

Covers all sub-routers mounted in /app/backend/server.py:
  health, auth, profile, invoices, public, splits, payouts, platforms,
  wallet, dashboard, tax, ai.
"""
import os
import uuid
import asyncio
from datetime import datetime, timezone, timedelta

import pytest
import requests
from motor.motor_asyncio import AsyncIOMotorClient


BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
MONGO_URL = "mongodb://localhost:27017"
DB_NAME = "test_database"


# ---------- fixtures ----------
@pytest.fixture(scope="session")
def seeded_user():
    """Insert a fresh test user + session_token directly in mongo."""
    async def _seed():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        uid = f"TEST_user_{uuid.uuid4().hex[:10]}"
        tok = f"test_session_{uuid.uuid4().hex}"
        await db.users.insert_one({
            "user_id": uid,
            "email": f"TEST_{uid}@example.com",
            "name": "Pytest Creator",
            "picture": None,
            "business_name": "Pytest Studio",
            "country": "US",
            "kyc_status": "pending",
            "default_currency": "USD",
            "crypto_address": "0xPytestAddr",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        exp = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        await db.user_sessions.insert_one({
            "user_id": uid, "session_token": tok, "expires_at": exp,
        })
        c.close()
        return uid, tok
    uid, tok = asyncio.get_event_loop().run_until_complete(_seed())
    return {"user_id": uid, "token": tok}


@pytest.fixture(scope="session")
def auth_headers(seeded_user):
    return {"Authorization": f"Bearer {seeded_user['token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def seeded_user_b():
    """Second seeded user used for cross-user authorization checks."""
    async def _seed():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        uid = f"TEST_user_{uuid.uuid4().hex[:10]}"
        tok = f"test_session_{uuid.uuid4().hex}"
        await db.users.insert_one({
            "user_id": uid,
            "email": f"TEST_{uid}@example.com",
            "name": "Pytest Other",
            "picture": None,
            "country": "US",
            "kyc_status": "pending",
            "default_currency": "USD",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        exp = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        await db.user_sessions.insert_one({
            "user_id": uid, "session_token": tok, "expires_at": exp,
        })
        c.close()
        return uid, tok
    uid, tok = asyncio.get_event_loop().run_until_complete(_seed())
    return {"user_id": uid, "token": tok}


@pytest.fixture(scope="session", autouse=True)
def cleanup(seeded_user, seeded_user_b):
    yield
    async def _wipe():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        for u in (seeded_user, seeded_user_b):
            uid = u["user_id"]
            for coll in ("users", "user_sessions", "invoices", "collaborators",
                         "payouts", "platform_connections", "platform_revenue",
                         "wallet_entries", "split_payouts"):
                await db[coll].delete_many({"user_id": uid})
        c.close()
    asyncio.get_event_loop().run_until_complete(_wipe())


# ---------- health ----------
class TestHealth:
    def test_root(self):
        r = requests.get(f"{API}/")
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is True
        assert d.get("service") == "quill"


# ---------- auth ----------
class TestAuth:
    def test_session_bad_id(self):
        r = requests.post(f"{API}/auth/session", json={"session_id": "definitely-not-real"})
        assert r.status_code == 401

    def test_session_missing(self):
        r = requests.post(f"{API}/auth/session", json={})
        assert r.status_code == 400

    def test_me_no_token(self):
        r = requests.get(f"{API}/auth/me")
        assert r.status_code == 401

    def test_me_with_token(self, auth_headers):
        r = requests.get(f"{API}/auth/me", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert d["email"].startswith("TEST_")
        assert "user_id" in d

    def test_logout(self, seeded_user):
        # use a throwaway second token so we don't kill the session for later tests
        async def _mk():
            c = AsyncIOMotorClient(MONGO_URL); db = c[DB_NAME]
            t = f"throwaway_{uuid.uuid4().hex}"
            await db.user_sessions.insert_one({
                "user_id": seeded_user["user_id"], "session_token": t,
                "expires_at": (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()})
            c.close(); return t
        tok = asyncio.get_event_loop().run_until_complete(_mk())
        r = requests.post(f"{API}/auth/logout", cookies={"session_token": tok})
        assert r.status_code == 200
        assert r.json().get("ok") is True


# ---------- profile ----------
class TestProfile:
    def test_update_profile(self, auth_headers):
        payload = {"crypto_address": "0xNewWallet1234", "country": "CA", "default_currency": "EUR"}
        r = requests.put(f"{API}/profile", json=payload, headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert d["crypto_address"] == "0xNewWallet1234"
        assert d["country"] == "CA"
        assert d["default_currency"] == "EUR"

        # verify via GET /auth/me
        me = requests.get(f"{API}/auth/me", headers=auth_headers).json()
        assert me["crypto_address"] == "0xNewWallet1234"

    def test_kyc(self, auth_headers):
        r = requests.post(f"{API}/profile/kyc", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["kyc_status"] == "verified"


# ---------- invoices ----------
class TestInvoices:
    invoice_id = None

    def test_create_invoice(self, auth_headers):
        payload = {
            "client_name": "Acme Corp",
            "client_email": "billing@acme.com",
            "items": [{"description": "Sponsorship", "quantity": 1, "unit_price": 1500}],
            "tax_percent": 10.0,
        }
        r = requests.post(f"{API}/invoices", json=payload, headers=auth_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["client_name"] == "Acme Corp"
        assert d["subtotal"] == 1500
        assert d["tax_amount"] == 150
        assert d["total"] == 1650
        assert d["status"] == "draft"
        assert d["number"].startswith("INV-")
        TestInvoices.invoice_id = d["invoice_id"]

    def test_list_invoices(self, auth_headers):
        r = requests.get(f"{API}/invoices", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and len(data) >= 1
        assert any(i["invoice_id"] == TestInvoices.invoice_id for i in data)

    def test_get_invoice(self, auth_headers):
        r = requests.get(f"{API}/invoices/{TestInvoices.invoice_id}", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["invoice_id"] == TestInvoices.invoice_id

    def test_get_invoice_not_found(self, auth_headers):
        r = requests.get(f"{API}/invoices/inv_nope", headers=auth_headers)
        assert r.status_code == 404

    def test_send_invoice(self, auth_headers):
        r = requests.post(f"{API}/invoices/{TestInvoices.invoice_id}/send",
                          json={"origin_url": "https://example.test"},
                          headers=auth_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "sent"
        assert d["sent_at"]

    def test_remind_invoice(self, auth_headers):
        r = requests.post(f"{API}/invoices/{TestInvoices.invoice_id}/remind",
                          json={"origin_url": "https://example.test"},
                          headers=auth_headers)
        assert r.status_code == 200
        assert r.json().get("ok") is True


# ---------- public + payment flow ----------
class TestPublicAndPayment:
    def test_public_invoice(self, auth_headers):
        # ensure we have an invoice
        inv_id = TestInvoices.invoice_id
        assert inv_id, "Invoice was not created earlier"
        r = requests.get(f"{API}/public/invoices/{inv_id}")
        assert r.status_code == 200
        d = r.json()
        assert "invoice" in d and "creator" in d
        assert "crypto_address" in d["creator"]
        # ensure no Stripe fields leak
        flat = str(d).lower()
        assert "stripe" not in flat
        assert "payment_intent" not in flat

    def test_mark_sent_persists_tx_hash(self, auth_headers):
        inv_id = TestInvoices.invoice_id
        r = requests.post(f"{API}/public/invoices/{inv_id}/mark-sent",
                          json={"tx_hash": "0xabcDEFtestHash"})
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "pending_confirmation"

        # verify tx_hash returned by authenticated list
        lst = requests.get(f"{API}/invoices", headers=auth_headers).json()
        inv = next(i for i in lst if i["invoice_id"] == inv_id)
        assert inv["status"] == "pending_confirmation"
        assert inv["payment_tx_hash"] == "0xabcDEFtestHash"

    def test_mark_sent_idempotent(self):
        """Re-marking a pending_confirmation invoice as sent must stay 200."""
        inv_id = TestInvoices.invoice_id
        r = requests.post(f"{API}/public/invoices/{inv_id}/mark-sent", json={})
        assert r.status_code == 200
        assert r.json()["status"] == "pending_confirmation"

    def test_confirm_payment_rejects_other_user(self, seeded_user_b):
        """A different user cannot confirm someone else's invoice → 404."""
        inv_id = TestInvoices.invoice_id
        headers_b = {"Authorization": f"Bearer {seeded_user_b['token']}"}
        r = requests.post(f"{API}/invoices/{inv_id}/confirm-payment", headers=headers_b)
        assert r.status_code == 404

    def test_confirm_payment(self, auth_headers):
        inv_id = TestInvoices.invoice_id
        r = requests.post(f"{API}/invoices/{inv_id}/confirm-payment", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "paid"

    def test_mark_sent_after_paid_rejects(self):
        """Once paid, public mark-sent must be rejected with 400."""
        inv_id = TestInvoices.invoice_id
        r = requests.post(f"{API}/public/invoices/{inv_id}/mark-sent", json={})
        assert r.status_code == 400


# ---------- splits ----------
class TestSplits:
    split_id = None

    def test_create_split(self, auth_headers):
        r = requests.post(f"{API}/splits",
                          json={"name": "Editor Bob", "email": "bob@example.com", "percent": 30, "role": "Editor"},
                          headers=auth_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["name"] == "Editor Bob"
        assert d["percent"] == 30
        TestSplits.split_id = d["split_id"]

    def test_list_splits(self, auth_headers):
        r = requests.get(f"{API}/splits", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert "collaborators" in d and "history" in d
        assert any(c["split_id"] == TestSplits.split_id for c in d["collaborators"])

    def test_exceeding_percent_blocked(self, auth_headers):
        r = requests.post(f"{API}/splits",
                          json={"name": "Greedy", "email": "g@e.com", "percent": 80},
                          headers=auth_headers)
        assert r.status_code == 400

    def test_delete_split(self, auth_headers):
        r = requests.delete(f"{API}/splits/{TestSplits.split_id}", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["deleted"] == 1


# ---------- payouts ----------
class TestPayouts:
    def test_payout_insufficient(self, auth_headers):
        # Try to withdraw a huge amount
        r = requests.post(f"{API}/payouts",
                          json={"amount": 999999.0, "currency": "USD", "method": "bank", "rail": "ach"},
                          headers=auth_headers)
        assert r.status_code == 400

    def test_payout_success_then_list(self, auth_headers):
        # Wallet has full credit from the paid invoice (non-custodial: no fee). Take small amount.
        w_before = requests.get(f"{API}/wallet", headers=auth_headers).json()
        available = float(w_before["balances"].get("USD", 0))
        if available < 1.0:
            pytest.skip(f"No USD balance to test payout (have {available})")
        r = requests.post(f"{API}/payouts",
                          json={"amount": 1.0, "currency": "USD", "method": "crypto", "rail": "usdc",
                                "destination": "0xPayoutTo"},
                          headers=auth_headers)
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "processing"
        lst = requests.get(f"{API}/payouts", headers=auth_headers).json()
        assert isinstance(lst, list) and len(lst) >= 1

        # Ledger should be debited so balance drops by exactly the payout amount
        w_after = requests.get(f"{API}/wallet", headers=auth_headers).json()
        new_available = float(w_after["balances"].get("USD", 0))
        assert round(available - new_available, 2) == 1.0
        assert any(
            e["type"] == "debit" and e.get("source") == "payout"
            for e in w_after["recent_entries"]
        )


# ---------- platforms ----------
class TestPlatforms:
    def test_unsupported_platform(self, auth_headers):
        r = requests.post(f"{API}/platforms/connect", json={"platform": "instagram"}, headers=auth_headers)
        assert r.status_code == 400

    def test_connect_sync_list(self, auth_headers):
        r = requests.post(f"{API}/platforms/connect",
                          json={"platform": "youtube", "handle": "@pytestchan"}, headers=auth_headers)
        assert r.status_code == 200

        r = requests.post(f"{API}/platforms/sync", headers=auth_headers)
        assert r.status_code == 200
        synced = r.json()["synced"]
        assert synced == 6, f"Expected 6 months synced, got {synced}"

        lst = requests.get(f"{API}/platforms", headers=auth_headers).json()
        assert any(c["platform"] == "youtube" for c in lst["connections"])
        assert len([r for r in lst["revenue"] if r["platform"] == "youtube"]) == 6

    def test_disconnect(self, auth_headers):
        r = requests.post(f"{API}/platforms/disconnect", json={"platform": "youtube"}, headers=auth_headers)
        assert r.status_code == 200
        lst = requests.get(f"{API}/platforms", headers=auth_headers).json()
        assert not any(c["platform"] == "youtube" for c in lst["connections"])


# ---------- wallet ----------
class TestWallet:
    def test_wallet_shape(self, auth_headers):
        r = requests.get(f"{API}/wallet", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert "balances" in d and isinstance(d["balances"], dict)
        assert "recent_entries" in d and isinstance(d["recent_entries"], list)


# ---------- dashboard ----------
class TestDashboard:
    def test_dashboard_shape(self, auth_headers):
        r = requests.get(f"{API}/dashboard", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        for k in ("kpis", "wallet", "chart", "recent_invoices"):
            assert k in d, f"missing {k}"
        assert isinstance(d["chart"], list)
        for pt in d["chart"]:
            assert "month" in pt


# ---------- tax ----------
class TestTax:
    def test_tax_summary_2026(self, auth_headers):
        r = requests.get(f"{API}/tax/summary?year=2026", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert d["year"] == 2026
        assert "invoice_revenue" in d
        assert "platform_revenue" in d
        assert "gross_total" in d


# ---------- AI ----------
class TestAI:
    def test_followup(self, auth_headers):
        inv_id = TestInvoices.invoice_id
        r = requests.post(f"{API}/ai/followup/{inv_id}", headers=auth_headers, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "draft" in d
        assert isinstance(d["draft"], str)
        assert len(d["draft"].strip()) > 20

    def test_forecast(self, auth_headers):
        r = requests.post(f"{API}/ai/forecast", headers=auth_headers, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "forecast" in d
        assert isinstance(d["forecast"], str)
        assert len(d["forecast"].strip()) > 20
