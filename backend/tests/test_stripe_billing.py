"""E2E tests for the Stripe fiat billing rail (Quill).

Tests against real Stripe TEST mode (sk_test_...) via the external preview URL.
Uses seeded test users from /app/memory/test_credentials.md.
"""
from __future__ import annotations

import os

import pytest
import requests

BASE_URL = (
    os.environ.get("REACT_APP_BACKEND_URL")
    or "https://creator-hub-1294.preview.emergentagent.com"
).rstrip("/")

# Seeded test-user session tokens. Pull from env so secrets stay out of git;
# fall back to the seeded defaults from /app/memory/test_credentials.md so
# the suite is still runnable in the preview env without extra setup.
FREE_TOKEN = os.environ.get("QUILL_FREE_TOKEN", "tok_free_1780294386656")
PRO_TOKEN = os.environ.get("QUILL_PRO_TOKEN", "tok_pro_1780294386656")

H_FREE = {"Authorization": f"Bearer {FREE_TOKEN}", "Content-Type": "application/json"}
H_PRO = {"Authorization": f"Bearer {PRO_TOKEN}", "Content-Type": "application/json"}

# Module-scoped cache to share between ordered tests
_state: dict = {}


# ---------- create-checkout-session ----------
class TestCreateCheckoutSession:
    def test_unauth_returns_401(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            json={"tier": "pro", "interval": "monthly"},
            timeout=30,
        )
        assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}: {r.text}"

    def test_invalid_tier_returns_400(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            headers=H_FREE,
            json={"tier": "enterprise", "interval": "monthly"},
            timeout=30,
        )
        assert r.status_code == 400, f"got {r.status_code}: {r.text}"

    def test_invalid_tier_free_returns_400(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            headers=H_FREE,
            json={"tier": "free", "interval": "monthly"},
            timeout=30,
        )
        assert r.status_code == 400

    def test_invalid_interval_returns_400(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            headers=H_FREE,
            json={"tier": "pro", "interval": "weekly"},
            timeout=30,
        )
        assert r.status_code == 400

    def test_pro_monthly_for_free_user(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            headers=H_FREE,
            json={"tier": "pro", "interval": "monthly"},
            timeout=60,
        )
        assert r.status_code == 200, f"got {r.status_code}: {r.text}"
        data = r.json()
        assert "url" in data and data["url"].startswith("https://checkout.stripe.com/"), data
        assert "session_id" in data and data["session_id"].startswith("cs_test_"), data
        assert data["tier"] == "pro"
        assert data["interval"] == "monthly"
        assert data["amount_usd"] == 12
        _state["free_session_id"] = data["session_id"]

        # Verify status endpoint now reports has_customer true
        s = requests.get(f"{BASE_URL}/api/stripe/status", headers=H_FREE, timeout=30)
        assert s.status_code == 200
        sdata = s.json()
        assert sdata.get("has_customer") is True, sdata
        assert sdata.get("configured") is True

    def test_team_annual_for_pro_user(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-checkout-session",
            headers=H_PRO,
            json={"tier": "team", "interval": "annual"},
            timeout=60,
        )
        assert r.status_code == 200, f"got {r.status_code}: {r.text}"
        data = r.json()
        assert data["url"].startswith("https://checkout.stripe.com/")
        assert data["session_id"].startswith("cs_test_")
        assert data["tier"] == "team"
        assert data["interval"] == "annual"
        assert data["amount_usd"] == 290
        _state["pro_session_id"] = data["session_id"]


# ---------- create-portal-session ----------
class TestCreatePortalSession:
    def test_unauth_returns_401(self):
        r = requests.post(f"{BASE_URL}/api/stripe/create-portal-session", timeout=30)
        assert r.status_code in (401, 403)

    def test_portal_after_checkout(self):
        # Free user just provisioned a customer in TestCreateCheckoutSession; portal must work
        assert "free_session_id" in _state, "checkout test must run first"
        r = requests.post(
            f"{BASE_URL}/api/stripe/create-portal-session",
            headers=H_FREE,
            timeout=60,
        )
        # NOTE: Stripe requires customer portal to be configured in dashboard.
        # If 502, capture detail.
        assert r.status_code == 200, f"got {r.status_code}: {r.text}"
        data = r.json()
        assert "url" in data, data
        assert data["url"].startswith("https://billing.stripe.com/"), data["url"]


# ---------- sync-checkout ----------
class TestSyncCheckout:
    def test_unauth_returns_401(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/sync-checkout",
            json={"session_id": "cs_test_xxx"},
            timeout=30,
        )
        assert r.status_code in (401, 403)

    def test_invalid_session_id_returns_400(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/sync-checkout",
            headers=H_FREE,
            json={"session_id": "not_a_session"},
            timeout=30,
        )
        assert r.status_code == 400

    def test_open_session_returns_not_activated(self):
        sid = _state.get("free_session_id")
        if not sid:
            pytest.skip("no session id from checkout test")
        r = requests.post(
            f"{BASE_URL}/api/stripe/sync-checkout",
            headers=H_FREE,
            json={"session_id": sid},
            timeout=60,
        )
        assert r.status_code == 200, f"got {r.status_code}: {r.text}"
        data = r.json()
        # Unpaid in test => session has no subscription yet => activated=False
        assert data.get("activated") is False, data
        # status should be 'open' / 'complete' etc — just verify present
        assert "status" in data or "payment_status" in data


# ---------- status ----------
class TestStatus:
    def test_unauth_returns_401(self):
        r = requests.get(f"{BASE_URL}/api/stripe/status", timeout=30)
        assert r.status_code in (401, 403)

    def test_status_shape(self):
        r = requests.get(f"{BASE_URL}/api/stripe/status", headers=H_PRO, timeout=30)
        assert r.status_code == 200
        d = r.json()
        # Required keys
        for k in ("configured", "has_customer", "provider", "subscription_id"):
            assert k in d, f"missing key {k} in {d}"
        assert d["configured"] is True


# ---------- webhook ----------
class TestWebhook:
    """STRIPE_WEBHOOK_SECRET is empty in this preview env, so the webhook
    route now fails CLOSED (503) — the previous fallback that accepted
    unsigned events was a privilege-escalation vector (any caller could
    synthesize checkout.session.completed and upgrade themselves).

    In prod the secret MUST be populated; once it is, bad signature → 400
    and properly-signed events → 200. Tests for that path require the
    Stripe SDK's signing helper and a known secret, so we exercise the
    fail-closed and bad-sig paths here.
    """

    def test_no_secret_returns_503(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/webhook",
            data="",
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        # Either 503 (secret missing - fail closed) or 400 (secret set, bad sig).
        # Both are acceptable; what we forbid is 200/500.
        assert r.status_code in (400, 503), f"got {r.status_code}: {r.text}"

    def test_bad_signature_does_not_500(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/webhook",
            data="not-json-{{{",
            headers={"Content-Type": "application/json", "stripe-signature": "t=1,v1=bogus"},
            timeout=30,
        )
        assert r.status_code != 500
        assert r.status_code in (400, 503)

    def test_unsigned_event_never_activates(self):
        # CRITICAL security test: an unsigned synthetic event MUST NOT
        # activate a subscription. Either 503 (no secret) or 400 (bad sig).
        r = requests.post(
            f"{BASE_URL}/api/stripe/webhook",
            json={
                "type": "checkout.session.completed",
                "data": {"object": {"metadata": {"user_id": "test-free-1780294386656"}}},
            },
            timeout=30,
        )
        assert r.status_code in (400, 503), f"unsigned event got {r.status_code}: {r.text}"
        assert r.status_code != 200, "unsigned event must not be accepted"
