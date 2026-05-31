"""PDF rendering + endpoint tests."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone

import pytest

# Ensure backend module path is on sys.path when run from /app/backend
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motor.motor_asyncio import AsyncIOMotorClient

from services.pdf import pdf_filename, render_invoice_pdf, invoice_html

MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# ──────────────────────────────────────────────────────────────────
# Pure render tests (no DB)
# ──────────────────────────────────────────────────────────────────
def _sample_inv(**overrides):
    base = {
        "invoice_id": "inv_pdf_test",
        "number": "INV-0042",
        "client_name": "Acme Studios",
        "client_email": "ops@acme.test",
        "currency": "USD",
        "items": [
            {"description": "Sponsored video — Quill app", "quantity": 1, "unit_price": 4500.00},
            {"description": "Story mention pack", "quantity": 2, "unit_price": 250.00},
        ],
        "tax_percent": 8.5,
        "subtotal": 5000.00,
        "tax_amount": 425.00,
        "total": 5425.00,
        "status": "sent",
        "due_date": "2026-03-15",
        "created_at": "2026-02-21T10:00:00+00:00",
        "notes": "Pay in USDC on Ethereum. Net 30.",
    }
    base.update(overrides)
    return base


def _sample_creator():
    return {
        "user_id": "u_creator",
        "email": "hi@studio.test",
        "name": "Jane Creator",
        "business_name": "Studio Quill",
        "crypto_address": "0x" + "ab" * 20,
    }


def test_render_pdf_returns_pdf_bytes():
    pdf = render_invoice_pdf(_sample_inv(), _sample_creator())
    assert isinstance(pdf, (bytes, bytearray))
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 1000  # non-trivial document


def test_render_pdf_paid_invoice_includes_tx():
    inv = _sample_inv(
        status="paid",
        paid_at="2026-02-22T11:30:00+00:00",
        payment_tx_hash="0xdeadbeef" + "0" * 56,
    )
    html = invoice_html(inv, _sample_creator())
    assert "Payment confirmed" in html
    assert "0xdeadbeef" in html
    # Light/print theme markers
    assert "color: #111" in html
    assert "Quill" in html


def test_render_pdf_handles_empty_items_and_no_notes():
    inv = _sample_inv(items=[], notes="", subtotal=0, tax_amount=0, total=0)
    pdf = render_invoice_pdf(inv, _sample_creator())
    assert pdf[:4] == b"%PDF"


def test_pdf_filename_sanitises():
    assert pdf_filename({"number": "INV-0001"}) == "Quill-INV-0001.pdf"
    assert pdf_filename({"number": "QU/0007 final?"}) == "Quill-QU-0007-final.pdf"
    assert pdf_filename({"number": None}) == "Quill-invoice.pdf"
    assert pdf_filename({}) == "Quill-invoice.pdf"


def test_html_escapes_user_content():
    inv = _sample_inv(client_name="<script>alert(1)</script>")
    html = invoice_html(inv, _sample_creator())
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


# ──────────────────────────────────────────────────────────────────
# Endpoint tests (auth + public) — exercised via app.router using ASGI
# ──────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def asgi_client():
    from httpx import AsyncClient, ASGITransport
    from server import app
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


async def _seed_invoice():
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    uid = f"TEST_pdf_{uuid.uuid4().hex[:8]}"
    iid = f"inv_pdf_{uuid.uuid4().hex[:10]}"
    token = f"tok_pdf_{uuid.uuid4().hex[:12]}"
    await db.users.insert_one({
        "user_id": uid,
        "email": f"{uid}@creator.test",
        "name": "PDF Creator",
        "business_name": "PDF Studio",
        "country": "US",
        "default_currency": "USD",
        "crypto_address": "0x" + "cd" * 20,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.user_sessions.insert_one({
        "user_id": uid,
        "session_token": token,
        "expires_at": datetime(2099, 1, 1, tzinfo=timezone.utc),
    })
    await db.invoices.insert_one({
        "invoice_id": iid,
        "user_id": uid,
        "number": "INV-PDF-1",
        "client_name": "PDF Client",
        "client_email": "pdf-client@example.com",
        "items": [{"description": "Test", "quantity": 1, "unit_price": 100.0}],
        "currency": "USD",
        "tax_percent": 0.0,
        "subtotal": 100.0,
        "tax_amount": 0.0,
        "total": 100.0,
        "status": "sent",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return uid, iid, token


async def _cleanup(uid, iid, token):
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    await db.users.delete_many({"user_id": uid})
    await db.user_sessions.delete_many({"session_token": token})
    await db.invoices.delete_many({"invoice_id": iid})


def test_auth_pdf_endpoint_returns_pdf(asgi_client):
    uid, iid, token = _run(_seed_invoice())
    try:
        resp = _run(asgi_client.get(
            f"/api/invoices/{iid}/pdf",
            headers={"Authorization": f"Bearer {token}"},
        ))
        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"] == "application/pdf"
        assert "attachment" in resp.headers["content-disposition"]
        assert "Quill-INV-PDF-1.pdf" in resp.headers["content-disposition"]
        assert resp.content[:4] == b"%PDF"
    finally:
        _run(_cleanup(uid, iid, token))


def test_auth_pdf_endpoint_requires_auth(asgi_client):
    resp = _run(asgi_client.get("/api/invoices/inv_anything/pdf"))
    assert resp.status_code in (401, 403)


def test_auth_pdf_endpoint_not_found_for_other_users_invoice(asgi_client):
    uid, iid, token = _run(_seed_invoice())
    # Seed a second user with their own session
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    other_uid = f"TEST_pdf_other_{uuid.uuid4().hex[:6]}"
    other_token = f"tok_other_{uuid.uuid4().hex[:8]}"
    _run(db.users.insert_one({
        "user_id": other_uid, "email": "other@test", "name": "Other",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }))
    _run(db.user_sessions.insert_one({
        "user_id": other_uid, "session_token": other_token,
        "expires_at": datetime(2099, 1, 1, tzinfo=timezone.utc),
    }))
    try:
        resp = _run(asgi_client.get(
            f"/api/invoices/{iid}/pdf",
            headers={"Authorization": f"Bearer {other_token}"},
        ))
        assert resp.status_code == 404
    finally:
        _run(_cleanup(uid, iid, token))
        _run(db.users.delete_many({"user_id": other_uid}))
        _run(db.user_sessions.delete_many({"session_token": other_token}))


def test_public_pdf_endpoint_returns_pdf(asgi_client):
    uid, iid, token = _run(_seed_invoice())
    try:
        # No auth header — public endpoint
        resp = _run(asgi_client.get(f"/api/public/invoices/{iid}/pdf"))
        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"] == "application/pdf"
        assert resp.content[:4] == b"%PDF"
    finally:
        _run(_cleanup(uid, iid, token))


def test_public_pdf_endpoint_404_on_unknown(asgi_client):
    resp = _run(asgi_client.get("/api/public/invoices/inv_nope/pdf"))
    assert resp.status_code == 404
