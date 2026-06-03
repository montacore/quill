"""Tax Season Pack backend tests — covers /stats, /waitlist, /preorder, /sync.

The Stripe API key is in TEST mode; we exercise the real Stripe sandbox for
session creation and verify error paths for /sync (bad session prefix, missing
metadata.product).
"""
import os
import time
import uuid

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# --- /stats ---
class TestStats:
    def test_stats_public_no_auth(self, session):
        r = session.get(f"{API}/tax-pack/stats", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        for k in ("paid_count", "waitlist_count", "target", "deposit_usd", "list_price_usd"):
            assert k in data, f"missing {k}"
        assert data["target"] == 100
        assert data["deposit_usd"] == 29
        assert data["list_price_usd"] == 99
        assert isinstance(data["paid_count"], int)
        assert isinstance(data["waitlist_count"], int)


# --- /waitlist ---
class TestWaitlist:
    def test_waitlist_invalid_email_4xx(self, session):
        r = session.post(f"{API}/tax-pack/waitlist", json={"email": "not-an-email"}, timeout=15)
        assert 400 <= r.status_code < 500, r.text

    def test_waitlist_idempotent(self, session):
        email = f"TEST_waitlist_{uuid.uuid4().hex[:8]}@example.com"

        # pre-count
        pre = session.get(f"{API}/tax-pack/stats", timeout=15).json()["waitlist_count"]

        r1 = session.post(f"{API}/tax-pack/waitlist", json={"email": email}, timeout=15)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1.get("ok") is True
        assert d1.get("status") == "waitlist"

        # Second call — must NOT double-count
        r2 = session.post(f"{API}/tax-pack/waitlist", json={"email": email}, timeout=15)
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2.get("ok") is True

        post = session.get(f"{API}/tax-pack/stats", timeout=15).json()["waitlist_count"]
        assert post - pre == 1, f"waitlist double-counted: pre={pre} post={post}"


# --- /preorder ---
class TestPreorder:
    @pytest.fixture(scope="class")
    def preorder_payload(self):
        return {"email": f"TEST_pre_{uuid.uuid4().hex[:8]}@example.com", "name": "Test Preorder"}

    @pytest.fixture(scope="class")
    def preorder_response(self, session, preorder_payload):
        r = session.post(f"{API}/tax-pack/preorder", json=preorder_payload, timeout=30)
        assert r.status_code == 200, r.text
        return r.json()

    def test_preorder_returns_stripe_session(self, preorder_response):
        d = preorder_response
        assert d.get("preorder_id", "").startswith("tp_")
        assert d.get("session_id", "").startswith("cs_"), d
        assert d.get("url", "").startswith("https://checkout.stripe.com/"), d
        assert d.get("amount_usd") == 29


# --- /sync ---
class TestSync:
    def test_sync_bad_prefix_400(self, session):
        r = session.post(f"{API}/tax-pack/sync", json={"session_id": "abc_not_cs"}, timeout=15)
        assert r.status_code == 400, r.text

    def test_sync_with_tax_pack_session(self, session):
        # First create a real preorder session
        email = f"TEST_sync_{uuid.uuid4().hex[:8]}@example.com"
        pre = session.post(f"{API}/tax-pack/preorder", json={"email": email}, timeout=30)
        assert pre.status_code == 200, pre.text
        sid = pre.json()["session_id"]

        time.sleep(1)  # give Stripe a moment

        r = session.post(f"{API}/tax-pack/sync", json={"session_id": sid}, timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("paid") is False
        assert d.get("payment_status") == "unpaid"
        assert d.get("amount_usd") == 29
        assert d.get("preorder_id", "").startswith("tp_")

    def test_sync_rejects_non_tax_pack_session(self, session):
        """Create a Stripe subscription-style checkout (no tax_pack metadata) and
        verify /sync rejects it with 400."""
        import stripe
        stripe.api_key = os.environ.get("STRIPE_API_KEY")
        if not stripe.api_key:
            pytest.skip("No STRIPE_API_KEY in env")
        # Read backend env directly
        with open("/app/backend/.env") as f:
            for line in f:
                if line.startswith("STRIPE_API_KEY="):
                    stripe.api_key = line.split("=", 1)[1].strip()
                    break
        if not stripe.api_key:
            pytest.skip("No STRIPE_API_KEY available")

        s = stripe.checkout.Session.create(
            mode="payment",
            payment_method_types=["card"],
            line_items=[{
                "quantity": 1,
                "price_data": {
                    "currency": "usd",
                    "unit_amount": 1000,
                    "product_data": {"name": "Not Tax Pack"},
                },
            }],
            metadata={"product": "something_else"},
            success_url="https://example.com/s",
            cancel_url="https://example.com/c",
        )
        r = session.post(f"{API}/tax-pack/sync", json={"session_id": s.id}, timeout=20)
        assert r.status_code == 400, r.text
