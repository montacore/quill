"""Backend E2E tests for Direct Wallet payment flow + Patreon platform rebrand."""
import os
import time
import uuid
import pytest
import requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")

mongo = MongoClient(MONGO_URL)
db = mongo[DB_NAME]


def _seed_user(suffix: str):
    user_id = f"test-user-{suffix}-{uuid.uuid4().hex[:6]}"
    token = f"test_session_{suffix}_{uuid.uuid4().hex[:8]}"
    db.users.insert_one({
        "user_id": user_id,
        "email": f"TEST_{suffix}_{user_id}@example.com",
        "name": f"Test Creator {suffix}",
        "picture": None,
        "business_name": "Test Studio",
        "country": "US",
        "kyc_status": "verified",
        "default_currency": "USD",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
    })
    return user_id, token


@pytest.fixture(scope="module")
def user_a():
    uid, tok = _seed_user("A")
    yield uid, tok
    db.users.delete_one({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
    db.invoices.delete_many({"user_id": uid})
    db.wallet_entries.delete_many({"user_id": uid})
    db.platform_connections.delete_many({"user_id": uid})
    db.platform_revenue.delete_many({"user_id": uid})


@pytest.fixture(scope="module")
def user_b():
    uid, tok = _seed_user("B")
    yield uid, tok
    db.users.delete_one({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
    db.invoices.delete_many({"user_id": uid})


def _h(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ---------- Setup: crypto address ----------
def test_save_crypto_address(user_a):
    uid, tok = user_a
    addr = "0xDEADBEEF" + uuid.uuid4().hex[:32]
    r = requests.put(f"{BASE_URL}/api/profile", headers=_h(tok), json={"crypto_address": addr})
    assert r.status_code == 200, r.text
    assert r.json()["crypto_address"] == addr


# ---------- Invoice lifecycle ----------
@pytest.fixture(scope="module")
def created_invoice(user_a):
    uid, tok = user_a
    payload = {
        "client_name": "TEST Acme",
        "client_email": "billing@acme-test.com",
        "items": [{"description": "Sponsorship", "quantity": 1, "unit_price": 1500}],
        "currency": "USD",
        "tax_percent": 0,
    }
    r = requests.post(f"{BASE_URL}/api/invoices", headers=_h(tok), json=payload)
    assert r.status_code == 200, r.text
    return r.json()


def test_create_invoice(created_invoice):
    assert created_invoice["status"] == "draft"
    assert created_invoice["total"] == 1500.0
    assert created_invoice["invoice_id"].startswith("inv_")


def test_send_invoice(user_a, created_invoice):
    uid, tok = user_a
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/invoices/{iid}/send", headers=_h(tok), json={"origin_url": "https://example.com"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "sent"


def test_public_invoice_returns_crypto_address(user_a, created_invoice):
    iid = created_invoice["invoice_id"]
    r = requests.get(f"{BASE_URL}/api/public/invoices/{iid}")
    assert r.status_code == 200
    data = r.json()
    assert data["invoice"]["invoice_id"] == iid
    assert "crypto_address" in data["creator"]
    assert data["creator"]["crypto_address"].startswith("0xDEADBEEF")


def test_mark_sent_no_auth(created_invoice):
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/public/invoices/{iid}/mark-sent",
                      json={"tx_hash": "0xabc123"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending_confirmation"


def test_mark_sent_idempotent(created_invoice):
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/public/invoices/{iid}/mark-sent", json={})
    assert r.status_code == 200
    assert r.json()["status"] == "pending_confirmation"


def test_confirm_payment_rejects_other_user(user_b, created_invoice):
    uid_b, tok_b = user_b
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/invoices/{iid}/confirm-payment", headers=_h(tok_b))
    assert r.status_code == 404


def test_confirm_payment_success(user_a, created_invoice):
    uid, tok = user_a
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/invoices/{iid}/confirm-payment", headers=_h(tok))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "paid"
    # Verify persistence
    g = requests.get(f"{BASE_URL}/api/invoices/{iid}", headers=_h(tok))
    assert g.json()["status"] == "paid"
    assert g.json()["paid_at"] is not None


def test_wallet_credit_with_platform_fee(user_a, created_invoice):
    uid, tok = user_a
    iid = created_invoice["invoice_id"]
    r = requests.get(f"{BASE_URL}/api/wallet", headers=_h(tok))
    assert r.status_code == 200
    entries = r.json()["recent_entries"]
    inv_entry = next((e for e in entries if e.get("invoice_id") == iid), None)
    assert inv_entry is not None, "Wallet credit entry not found"
    # 1500 - 1.5% = 1477.50, fee = 22.50
    assert inv_entry["amount"] == 1477.50
    assert inv_entry["fee"] == 22.50
    assert inv_entry["type"] == "credit"


def test_mark_sent_after_paid_rejects(created_invoice):
    iid = created_invoice["invoice_id"]
    r = requests.post(f"{BASE_URL}/api/public/invoices/{iid}/mark-sent", json={})
    assert r.status_code == 400


# ---------- Platforms: Patreon accepted, Stripe rejected ----------
def test_connect_patreon(user_a):
    uid, tok = user_a
    r = requests.post(f"{BASE_URL}/api/platforms/connect", headers=_h(tok),
                      json={"platform": "patreon", "handle": "test_handle"})
    assert r.status_code == 200


def test_connect_stripe_rejected(user_a):
    uid, tok = user_a
    r = requests.post(f"{BASE_URL}/api/platforms/connect", headers=_h(tok),
                      json={"platform": "stripe"})
    assert r.status_code == 400


def test_connect_youtube_twitch(user_a):
    uid, tok = user_a
    for p in ("youtube", "twitch"):
        r = requests.post(f"{BASE_URL}/api/platforms/connect", headers=_h(tok),
                          json={"platform": p, "handle": f"handle_{p}"})
        assert r.status_code == 200


def test_sync_produces_revenue(user_a):
    uid, tok = user_a
    r = requests.post(f"{BASE_URL}/api/platforms/sync", headers=_h(tok))
    assert r.status_code == 200
    assert r.json()["synced"] > 0
    # Verify platform_revenue rows exist for all 3
    g = requests.get(f"{BASE_URL}/api/platforms", headers=_h(tok))
    plats = {row["platform"] for row in g.json()["revenue"]}
    assert {"youtube", "twitch", "patreon"}.issubset(plats)


def test_dashboard_chart_no_stripe_has_patreon(user_a):
    uid, tok = user_a
    r = requests.get(f"{BASE_URL}/api/dashboard", headers=_h(tok))
    assert r.status_code == 200
    chart = r.json()["chart"]
    assert len(chart) > 0
    keys = set(chart[0].keys())
    assert "Stripe" not in keys
    assert {"YouTube", "Twitch", "Patreon", "Invoices"}.issubset(keys)
