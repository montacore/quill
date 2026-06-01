"""Backend tests for P0 monetization features: Branding, Paywall, Public invoice fields, PDF.

Seeded users (created via mongosh before run):
  FREE_TOKEN / FREE_USER_ID -> subscription_tier='free'
  PRO_TOKEN  / PRO_USER_ID  -> subscription_tier='pro'
"""
import os
import base64
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://creator-hub-1294.preview.emergentagent.com").rstrip("/")

FREE_TOKEN = os.environ["FREE_TOKEN"]
PRO_TOKEN = os.environ["PRO_TOKEN"]
FREE_USER_ID = os.environ["FREE_USER_ID"]
PRO_USER_ID = os.environ["PRO_USER_ID"]


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


# ---------------- Branding (PUT /api/profile) ----------------
class TestBrandingValidation:
    def test_valid_branding_persists(self):
        tiny_png_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
        logo = f"data:image/png;base64,{tiny_png_b64}"
        r = requests.put(f"{BASE_URL}/api/profile", json={
            "tax_id": "EIN-12-3456789",
            "brand_color": "#a1b2c3",
            "logo_url": logo,
            "invoice_theme": "atelier",
        }, headers=_h(PRO_TOKEN))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["tax_id"] == "EIN-12-3456789"
        assert d["brand_color"] == "#A1B2C3"  # normalized uppercase
        assert d["logo_url"] == logo
        assert d["invoice_theme"] == "atelier"

        # GET via /auth/me to confirm persistence
        me = requests.get(f"{BASE_URL}/api/auth/me", headers=_h(PRO_TOKEN))
        assert me.status_code == 200
        mu = me.json()
        assert mu["invoice_theme"] == "atelier"
        assert mu["brand_color"] == "#A1B2C3"

    def test_invalid_brand_color_word(self):
        r = requests.put(f"{BASE_URL}/api/profile", json={"brand_color": "red"}, headers=_h(PRO_TOKEN))
        assert r.status_code == 422, r.text

    def test_invalid_brand_color_short(self):
        r = requests.put(f"{BASE_URL}/api/profile", json={"brand_color": "#XYZ"}, headers=_h(PRO_TOKEN))
        assert r.status_code == 422, r.text

    def test_invalid_theme(self):
        r = requests.put(f"{BASE_URL}/api/profile", json={"invoice_theme": "neon"}, headers=_h(PRO_TOKEN))
        assert r.status_code == 422, r.text

    def test_non_image_logo_rejected(self):
        r = requests.put(f"{BASE_URL}/api/profile", json={
            "logo_url": "data:application/pdf;base64,AAAA"
        }, headers=_h(PRO_TOKEN))
        assert r.status_code == 422, r.text

    def test_oversize_logo_rejected(self):
        big = "A" * (520 * 1024)
        r = requests.put(f"{BASE_URL}/api/profile", json={
            "logo_url": f"data:image/png;base64,{big}"
        }, headers=_h(PRO_TOKEN))
        assert r.status_code == 422, r.text

    def test_all_four_themes_accepted(self):
        for t in ["mono", "atelier", "manuscript", "modernist"]:
            r = requests.put(f"{BASE_URL}/api/profile", json={"invoice_theme": t}, headers=_h(PRO_TOKEN))
            assert r.status_code == 200, f"{t}: {r.text}"
            assert r.json()["invoice_theme"] == t


# ---------------- Soft Paywall (POST /api/invoices) ----------------
class TestPaywall:
    @classmethod
    def setup_class(cls):
        # Wipe any existing invoices for our test users to start clean
        import pymongo
        c = pymongo.MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        c[os.environ.get("DB_NAME", "test_database")].invoices.delete_many({"user_id": {"$in": [FREE_USER_ID, PRO_USER_ID]}})

    @staticmethod
    def _payload(n):
        return {
            "client_name": f"TEST Client {n}",
            "client_email": f"client{n}@test.io",
            "items": [{"description": "Work", "quantity": 1, "unit_price": 100.0}],
        }

    def test_free_tier_first_three_succeed(self):
        for i in range(3):
            r = requests.post(f"{BASE_URL}/api/invoices", json=self._payload(i), headers=_h(FREE_TOKEN))
            assert r.status_code == 200, f"#{i}: {r.text}"

    def test_free_tier_fourth_blocked(self):
        r = requests.post(f"{BASE_URL}/api/invoices", json=self._payload(99), headers=_h(FREE_TOKEN))
        assert r.status_code == 402, r.text
        assert "Free plan" in (r.json().get("detail") or "")

    def test_pro_tier_beyond_three_allowed(self):
        for i in range(5):
            r = requests.post(f"{BASE_URL}/api/invoices", json=self._payload(i), headers=_h(PRO_TOKEN))
            assert r.status_code == 200, f"pro #{i}: {r.text}"


# ---------------- Public invoice payload ----------------
class TestPublicInvoice:
    @classmethod
    def setup_class(cls):
        # Set known branding on free user
        requests.put(f"{BASE_URL}/api/profile", json={
            "brand_color": "#123456",
            "invoice_theme": "manuscript",
            "tax_id": "TAX-FREE-1",
        }, headers=_h(FREE_TOKEN))
        # Get one invoice id from free user
        lst = requests.get(f"{BASE_URL}/api/invoices", headers=_h(FREE_TOKEN)).json()
        assert lst, "Need at least one invoice from TestPaywall run"
        cls.free_invoice_id = lst[0]["invoice_id"]

        lst2 = requests.get(f"{BASE_URL}/api/invoices", headers=_h(PRO_TOKEN)).json()
        assert lst2
        cls.pro_invoice_id = lst2[0]["invoice_id"]

    def test_public_payload_includes_branding(self):
        r = requests.get(f"{BASE_URL}/api/public/invoices/{self.free_invoice_id}")
        assert r.status_code == 200, r.text
        d = r.json()
        c = d["creator"]
        assert c["brand_color"] == "#123456"
        assert c["invoice_theme"] == "manuscript"
        assert c["tax_id"] == "TAX-FREE-1"
        assert c["subscription_tier"] == "free"
        assert "logo_url" in c

    def test_public_payload_pro_tier(self):
        r = requests.get(f"{BASE_URL}/api/public/invoices/{self.pro_invoice_id}")
        assert r.status_code == 200
        assert r.json()["creator"]["subscription_tier"] == "pro"

    def test_public_pdf_free_unpaid(self):
        r = requests.get(f"{BASE_URL}/api/public/invoices/{self.free_invoice_id}/pdf")
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert r.content[:4] == b"%PDF"

    def test_public_pdf_pro(self):
        r = requests.get(f"{BASE_URL}/api/public/invoices/{self.pro_invoice_id}/pdf")
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert r.content[:4] == b"%PDF"

    def test_public_pdf_paid_invoice(self):
        # Flip pro invoice to paid via DB, then re-fetch PDF
        import pymongo
        c = pymongo.MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        c[os.environ.get("DB_NAME", "test_database")].invoices.update_one(
            {"invoice_id": self.pro_invoice_id}, {"$set": {"status": "paid"}}
        )
        r = requests.get(f"{BASE_URL}/api/public/invoices/{self.pro_invoice_id}/pdf")
        assert r.status_code == 200
        assert r.content[:4] == b"%PDF"
