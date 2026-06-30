"""Iteration 23 backend tests.

Coverage:
  - Crypto subscription invoice creation (ETH + BTC + invalid chain)
  - Billing status reports enabled_chains + platform wallets
  - Patreon owner-stats endpoint
  - Renewal poller helpers importable + safe to call
  - Email renewal helper exists
"""
import importlib
import os
import sys

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")
PRO_TOKEN = "tok_pro_1780294386656"
HEADERS = {"Authorization": f"Bearer {PRO_TOKEN}", "Content-Type": "application/json"}

# Ensure backend importable for poller test
sys.path.insert(0, "/app/backend")


# ── Billing status ───────────────────────────────────────────────────────
class TestBillingStatus:
    def test_status_reports_both_chains_live(self):
        r = requests.get(f"{BASE_URL}/api/billing/status", headers=HEADERS, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "enabled_chains" in data
        assert set(data["enabled_chains"]) == {"eth", "btc"}, data["enabled_chains"]
        wallets = data["platform_wallets"]
        assert wallets["eth"] == "0x00378c6c70161968f463992a2fc6bd4e48ecc1d7"
        assert wallets["btc"] == "3ErYhtDVxv66x6LmT5sLj1yqJNaex4mpnE"


# ── Subscription creation ────────────────────────────────────────────────
class TestSubscribe:
    def test_subscribe_eth_returns_eth_wallet(self):
        r = requests.post(
            f"{BASE_URL}/api/billing/subscribe",
            headers=HEADERS,
            json={"tier": "pro", "interval": "monthly", "chain": "eth"},
            timeout=20,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["pay_to_address"] == "0x00378c6c70161968f463992a2fc6bd4e48ecc1d7"
        assert data["chain"] == "eth"
        assert data["amount_usd"] == 12
        assert data["sub_invoice_id"].startswith("si_")
        assert data["amount_crypto"] > 0

    def test_subscribe_btc_returns_btc_wallet(self):
        r = requests.post(
            f"{BASE_URL}/api/billing/subscribe",
            headers=HEADERS,
            json={"tier": "pro", "interval": "monthly", "chain": "btc"},
            timeout=20,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["pay_to_address"] == "3ErYhtDVxv66x6LmT5sLj1yqJNaex4mpnE"
        assert data["chain"] == "btc"

    def test_subscribe_invalid_chain_400(self):
        r = requests.post(
            f"{BASE_URL}/api/billing/subscribe",
            headers=HEADERS,
            json={"tier": "pro", "interval": "monthly", "chain": "doge"},
            timeout=15,
        )
        assert r.status_code == 400


# ── Wallet validation helper ─────────────────────────────────────────────
class TestWalletValidation:
    def test_wallet_is_live_validates_format(self, monkeypatch):
        from routes import billing
        # Save current wallets
        original = dict(billing.PLATFORM_WALLETS)
        try:
            billing.PLATFORM_WALLETS["eth"] = ""
            assert billing._wallet_is_live("eth") is False
            billing.PLATFORM_WALLETS["eth"] = "0x123"  # bad length
            assert billing._wallet_is_live("eth") is False
            billing.PLATFORM_WALLETS["eth"] = "0x" + "a" * 40
            assert billing._wallet_is_live("eth") is True
            billing.PLATFORM_WALLETS["btc"] = ""
            assert billing._wallet_is_live("btc") is False
            billing.PLATFORM_WALLETS["btc"] = "3ErYhtDVxv66x6LmT5sLj1yqJNaex4mpnE"
            assert billing._wallet_is_live("btc") is True
        finally:
            billing.PLATFORM_WALLETS.update(original)


# ── Patreon owner stats ─────────────────────────────────────────────────
class TestPatreonOwnerStats:
    def test_patreon_owner_stats_live(self):
        r = requests.get(
            f"{BASE_URL}/api/platforms/patreon/owner-stats",
            headers=HEADERS,
            timeout=20,
        )
        assert r.status_code == 200, f"{r.status_code} {r.text}"
        d = r.json()
        assert d.get("configured") is True
        assert d.get("creator_name") == "Jeremy Nallie"
        assert d.get("vanity") == "JeremyNallie"
        assert d.get("campaign_id") == "16325843"
        assert d.get("patron_count", -1) >= 0
        assert d.get("monthly_income_usd", -1) >= 0
        assert d.get("lifetime_support_cents", -1) >= 0
        assert "fetched_at" in d


# ── Renewal poller helpers ───────────────────────────────────────────────
class TestRenewalPoller:
    def test_imports_resolve(self):
        from services.sub_poller import _scan_renewals_due, _scan_expirations, _scan_once  # noqa: F401
        assert callable(_scan_renewals_due)
        assert callable(_scan_expirations)

    def test_email_renewal_helper_exists(self):
        from services import email as email_svc
        assert hasattr(email_svc, "send_renewal_email")
        assert callable(email_svc.send_renewal_email)

    @pytest.mark.asyncio
    async def test_scan_renewals_idempotent(self):
        from services.sub_poller import _scan_renewals_due, _scan_expirations
        # Run twice — second call must mint 0 additional (idempotent).
        first = await _scan_renewals_due()
        second = await _scan_renewals_due()
        assert isinstance(first, int)
        assert isinstance(second, int)
        # Second call should be 0 unless brand-new pro users appeared.
        assert second == 0
        # Expirations should also run without error.
        exp = await _scan_expirations()
        assert isinstance(exp, int)
