"""Iteration 21 — regression-safety test for code-quality refactor pass.

Verifies that the following endpoints still respond correctly after:
- useCallback wrapping on frontend hooks (no backend change)
- stripe_billing.py: extraction of _resolve_user_id_from_event helper
- platforms.py: token-stripping behaviour shipped earlier
- oauth.py: Google OAuth start endpoint shipped earlier
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")
PRO_TOKEN = os.environ.get("PRO_TOKEN", "tok_pro_1780294386656")
FREE_TOKEN = os.environ.get("FREE_TOKEN", "tok_free_1780294386656")


@pytest.fixture(scope="module")
def pro_session():
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {PRO_TOKEN}",
        "Content-Type": "application/json",
    })
    return s


@pytest.fixture(scope="module")
def free_session():
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {FREE_TOKEN}",
        "Content-Type": "application/json",
    })
    return s


# ---------- Auth sanity ----------
class TestAuthSanity:
    def test_auth_me_pro(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/auth/me")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("subscription_tier") == "pro"
        assert d.get("user_id") == "test-pro-1780294386656"


# ---------- Dashboard ----------
class TestDashboard:
    def test_dashboard_pro(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/dashboard")
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("kpis", "onboarding", "chart", "recent_invoices"):
            assert k in d, f"missing key: {k}"
        assert isinstance(d["recent_invoices"], list)


# ---------- Invoices ----------
class TestInvoices:
    def test_invoices_list(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/invoices")
        assert r.status_code == 200, r.text
        d = r.json()
        # tolerate either list or paginated object
        assert isinstance(d, (list, dict))


# ---------- Billing ----------
class TestBilling:
    def test_billing_status_pro(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/billing/status")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "tier" in d
        assert d["tier"] in ("free", "pro", "starter", "scale", "enterprise")

    def test_billing_status_free(self, free_session):
        r = free_session.get(f"{BASE_URL}/api/billing/status")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("tier") == "free"


# ---------- Wallet ----------
class TestWallet:
    def test_wallet(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/wallet")
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d, dict)

    def test_payouts(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/payouts")
        assert r.status_code == 200, r.text


# ---------- Tax Pack ----------
class TestTaxPack:
    def test_tax_pack_stats(self):
        # public endpoint
        r = requests.get(f"{BASE_URL}/api/tax-pack/stats")
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("paid_count", "waitlist_count", "target", "deposit_usd"):
            assert k in d, f"missing key: {k}"


# ---------- Stripe (refactor target) ----------
class TestStripeStatus:
    """Critical: verifies stripe_billing.py still imports/runs after extracting
    _resolve_user_id_from_event helper."""

    def test_stripe_status(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/stripe/status")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "configured" in d
        assert isinstance(d["configured"], bool)


# ---------- Platforms (token-stripping) ----------
class TestPlatforms:
    def test_platforms_list_no_tokens_leaked(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/platforms")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "connections" in d
        assert isinstance(d["connections"], list)
        forbidden = {"access_token", "refresh_token", "token_expires_at"}
        for conn in d["connections"]:
            leaked = forbidden.intersection(conn.keys())
            assert not leaked, f"leaked token fields: {leaked} in {conn}"


# ---------- Google OAuth start (recently shipped) ----------
class TestGoogleOAuthStart:
    def test_oauth_google_start(self, pro_session):
        r = pro_session.get(f"{BASE_URL}/api/oauth/google/start")
        # The endpoint may require platform query (?platform=youtube) — try both.
        if r.status_code != 200:
            r = pro_session.get(f"{BASE_URL}/api/oauth/google/start?platform=youtube")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "url" in d, d
        assert "accounts.google.com" in d["url"]
