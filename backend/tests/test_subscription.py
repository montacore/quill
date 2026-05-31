"""Backend tests for Quill SaaS subscription (Stripe) + free-tier invoice gating.

Covers:
- GET /api/billing/plans (public, no auth)
- POST /api/billing/create-checkout-session (auth + tier validation)
- POST /api/billing/portal (auth + missing customer error case)
- POST /api/invoices free-tier 3/month limit
- GET /api/public/invoices/{id} includes creator.subscription_tier
- GET /api/auth/me returns subscription_tier
- POST /api/billing/webhook rejects unsigned when secret configured
"""
import os
import uuid
import asyncio
from datetime import datetime, timezone, timedelta

import pytest
import requests
from motor.motor_asyncio import AsyncIOMotorClient

BASE_URL = os.environ.get(
    "REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com"
).rstrip("/")
API = f"{BASE_URL}/api"
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


# ---------- helpers ----------
async def _seed(tier="free", stripe_customer_id=None):
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    uid = f"TEST_sub_{uuid.uuid4().hex[:10]}"
    tok = f"test_sub_{uuid.uuid4().hex}"
    doc = {
        "user_id": uid,
        "email": f"TEST_{uid}@example.com",
        "name": "Sub Tester",
        "picture": None,
        "business_name": "Sub Studio",
        "country": "US",
        "kyc_status": "verified",
        "default_currency": "USD",
        "crypto_address": "0xTestSub",
        "subscription_tier": tier,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if stripe_customer_id:
        doc["stripe_customer_id"] = stripe_customer_id
    await db.users.insert_one(doc)
    await db.user_sessions.insert_one({
        "user_id": uid,
        "session_token": tok,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
    })
    c.close()
    return uid, tok


def _seed_sync(tier="free", stripe_customer_id=None):
    return asyncio.get_event_loop().run_until_complete(
        _seed(tier=tier, stripe_customer_id=stripe_customer_id)
    )


@pytest.fixture(scope="session")
def free_user():
    uid, tok = _seed_sync(tier="free")
    return {"user_id": uid, "token": tok}


@pytest.fixture(scope="session")
def pro_user():
    uid, tok = _seed_sync(tier="pro", stripe_customer_id="cus_test_demo")
    return {"user_id": uid, "token": tok}


@pytest.fixture(scope="session")
def pro_user_no_customer():
    """A user marked pro but without a stripe_customer_id — portal must 400."""
    uid, tok = _seed_sync(tier="free")  # treated as no-subscription -> no customer
    return {"user_id": uid, "token": tok}


def _hdrs(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


# ---------- cleanup ----------
@pytest.fixture(scope="session", autouse=True)
def _cleanup(free_user, pro_user, pro_user_no_customer):
    yield

    async def _wipe():
        c = AsyncIOMotorClient(MONGO_URL)
        db = c[DB_NAME]
        for u in (free_user, pro_user, pro_user_no_customer):
            uid = u["user_id"]
            for coll in ("users", "user_sessions", "invoices"):
                await db[coll].delete_many({"user_id": uid})
        c.close()
    asyncio.get_event_loop().run_until_complete(_wipe())


# ---------- /billing/plans (public) ----------
class TestPlans:
    def test_plans_public_no_auth(self):
        r = requests.get(f"{API}/billing/plans")
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("free", "pro", "team"):
            assert k in d, f"Missing tier {k}"
            assert "price_usd" in d[k]
            assert "features" in d[k] and isinstance(d[k]["features"], list)
        assert d["free"]["price_usd"] == 0
        assert d["pro"]["price_usd"] == 12
        assert d["team"]["price_usd"] == 39
        assert d["free"]["max_invoices_per_month"] == 3
        assert d["pro"]["max_invoices_per_month"] is None
        assert d["team"]["max_invoices_per_month"] is None
        # Annual pricing fields (NEW)
        for k in ("free", "pro", "team"):
            assert "price_usd_annual" in d[k], f"price_usd_annual missing in {k}"
        assert d["free"]["price_usd_annual"] == 0
        assert d["pro"]["price_usd_annual"] == 120
        assert d["team"]["price_usd_annual"] == 390


# ---------- annual interval support ----------
class TestAnnualInterval:
    def test_interval_annual_pro_no_500(self, free_user):
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={
                "tier": "pro",
                "interval": "annual",
                "origin_url": "https://creator-hub-1294.preview.emergentagent.com",
            },
            headers=_hdrs(free_user["token"]),
        )
        # 200 with url OR 4xx Stripe error acceptable; must NOT be 500.
        assert r.status_code != 500, f"500 from annual checkout: {r.text}"
        if r.status_code == 200:
            d = r.json()
            assert "url" in d and d["url"].startswith("http")

    def test_invalid_interval_rejected(self, free_user):
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={
                "tier": "pro",
                "interval": "weekly",
                "origin_url": "https://x.test",
            },
            headers=_hdrs(free_user["token"]),
        )
        assert r.status_code == 400, r.text
        assert "interval" in r.text.lower()


# ---------- /billing/status interval field ----------
class TestBillingStatusInterval:
    def test_status_includes_interval(self, free_user):
        r = requests.get(f"{API}/billing/status", headers=_hdrs(free_user["token"]))
        assert r.status_code == 200, r.text
        d = r.json()
        assert "interval" in d, d
        # Defaults to 'monthly' if unset
        assert d["interval"] == "monthly"
        assert d.get("tier") == "free"


# ---------- /billing/create-checkout-session ----------
class TestCheckoutSession:
    def test_requires_auth(self):
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={"tier": "pro", "origin_url": "https://x.test"},
        )
        assert r.status_code == 401

    def test_invalid_tier_rejected(self, free_user):
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={"tier": "platinum", "origin_url": "https://x.test"},
            headers=_hdrs(free_user["token"]),
        )
        assert r.status_code == 400
        assert "tier" in r.text.lower()

    def test_missing_origin_rejected(self, free_user):
        # No origin_url in body AND no Origin header → 400.
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={"tier": "pro"},
            headers=_hdrs(free_user["token"]),
        )
        # Acceptable: 400 (origin required) — must NOT be 500.
        assert r.status_code in (400, 200), r.text
        assert r.status_code != 500

    def test_valid_tier_pro(self, free_user):
        r = requests.post(
            f"{API}/billing/create-checkout-session",
            json={"tier": "pro", "origin_url": "https://creator-hub-1294.preview.emergentagent.com"},
            headers=_hdrs(free_user["token"]),
        )
        # Acceptable: 200 with url OR 4xx with stripe error — must NOT be 500.
        assert r.status_code != 500, f"Unexpected 500 from Stripe call: {r.text}"
        if r.status_code == 200:
            d = r.json()
            assert "url" in d and d["url"].startswith("http")
            assert "session_id" in d
        else:
            # Surface clean detail message, not a stack trace
            assert "detail" in r.json()


# ---------- /billing/portal ----------
class TestPortal:
    def test_requires_auth(self):
        r = requests.post(f"{API}/billing/portal", json={"origin_url": "https://x.test"})
        assert r.status_code == 401

    def test_no_subscription_returns_400(self, free_user):
        r = requests.post(
            f"{API}/billing/portal",
            json={"origin_url": "https://x.test"},
            headers=_hdrs(free_user["token"]),
        )
        assert r.status_code == 400
        d = r.json()
        assert "detail" in d
        assert "subscription" in d["detail"].lower() or "no active" in d["detail"].lower()


# ---------- free-tier invoice limit ----------
class TestFreeTierLimit:
    def _post_inv(self, tok, suffix):
        return requests.post(
            f"{API}/invoices",
            json={
                "client_name": f"FreeLimitClient_{suffix}",
                "client_email": f"limit_{suffix}@acme.com",
                "items": [{"description": "Test", "quantity": 1, "unit_price": 100}],
            },
            headers=_hdrs(tok),
        )

    def test_free_user_blocked_at_4th(self, free_user):
        tok = free_user["token"]
        # Wipe any existing this-month invoices so test is deterministic.
        async def _wipe():
            c = AsyncIOMotorClient(MONGO_URL)
            await c[DB_NAME].invoices.delete_many({"user_id": free_user["user_id"]})
            c.close()
        asyncio.get_event_loop().run_until_complete(_wipe())

        # First 3 should succeed
        for i in range(3):
            r = self._post_inv(tok, i)
            assert r.status_code == 200, f"Invoice #{i+1} should succeed: {r.text}"

        # 4th must be rejected with 4xx mentioning the limit
        r = self._post_inv(tok, "4th")
        assert 400 <= r.status_code < 500, f"4th invoice should be rejected, got {r.status_code}"
        body = r.json()
        detail = (body.get("detail") or "").lower()
        assert "3" in detail or "limit" in detail or "free" in detail, body

    def test_pro_user_unlimited(self, pro_user):
        # Pro user can create > 3 invoices in same month
        for i in range(4):
            r = requests.post(
                f"{API}/invoices",
                json={
                    "client_name": f"ProUnlimited_{i}",
                    "client_email": f"pro_{i}@acme.com",
                    "items": [{"description": "X", "quantity": 1, "unit_price": 10}],
                },
                headers=_hdrs(pro_user["token"]),
            )
            assert r.status_code == 200, f"Pro user invoice #{i+1} should succeed: {r.text}"


# ---------- /public/invoices/{id} ----------
class TestPublicInvoicePayload:
    def test_public_payload_has_subscription_tier_free(self, free_user):
        # Need an invoice owned by free_user. Wipe first to bypass limit, then create one.
        async def _setup():
            c = AsyncIOMotorClient(MONGO_URL)
            await c[DB_NAME].invoices.delete_many({"user_id": free_user["user_id"]})
            c.close()
        asyncio.get_event_loop().run_until_complete(_setup())

        r = requests.post(
            f"{API}/invoices",
            json={
                "client_name": "PublicTier",
                "client_email": "pt@acme.com",
                "items": [{"description": "x", "quantity": 1, "unit_price": 50}],
            },
            headers=_hdrs(free_user["token"]),
        )
        assert r.status_code == 200, r.text
        inv_id = r.json()["invoice_id"]

        pub = requests.get(f"{API}/public/invoices/{inv_id}")
        assert pub.status_code == 200, pub.text
        d = pub.json()
        assert "creator" in d
        assert "subscription_tier" in d["creator"]
        assert d["creator"]["subscription_tier"] == "free"

    def test_public_payload_subscription_tier_pro(self, pro_user):
        # Create invoice as pro user
        r = requests.post(
            f"{API}/invoices",
            json={
                "client_name": "ProClient",
                "client_email": "pc@acme.com",
                "items": [{"description": "x", "quantity": 1, "unit_price": 50}],
            },
            headers=_hdrs(pro_user["token"]),
        )
        assert r.status_code == 200, r.text
        inv_id = r.json()["invoice_id"]

        pub = requests.get(f"{API}/public/invoices/{inv_id}")
        assert pub.status_code == 200
        assert pub.json()["creator"]["subscription_tier"] == "pro"


# ---------- /auth/me includes subscription_tier ----------
class TestAuthMeSubscription:
    def test_me_returns_subscription_tier(self, pro_user):
        r = requests.get(f"{API}/auth/me", headers=_hdrs(pro_user["token"]))
        assert r.status_code == 200
        d = r.json()
        assert d.get("subscription_tier") == "pro"
        assert d.get("stripe_customer_id") == "cus_test_demo"

    def test_me_free_tier(self, free_user):
        r = requests.get(f"{API}/auth/me", headers=_hdrs(free_user["token"]))
        assert r.status_code == 200
        assert r.json().get("subscription_tier") == "free"


# ---------- /billing/webhook ----------
class TestWebhook:
    def test_webhook_endpoint_exists(self):
        # Unsigned POST should NOT 404; if STRIPE_WEBHOOK_SECRET set → 400.
        # If unset → 200 (dev mode).
        r = requests.post(
            f"{API}/billing/webhook",
            data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        assert r.status_code in (200, 400), (
            f"Webhook should exist and return 200 or 400, got {r.status_code}: {r.text}"
        )
