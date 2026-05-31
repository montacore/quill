"""Unit tests for money-movement email dispatch.

We patch `services.email.send_email_async` (re-exported into the
invoice_engine namespace) and verify `apply_paid_invoice` triggers:
  1) creator "money-in" confirmation
  2) client receipt
  3) one "split-scheduled" mail per collaborator with an email

We also verify the HTML templates contain the expected facts.
"""
from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

# Reuse the same env wiring as the rest of the suite.
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# ────────────────────────────────────────────────────────────────────
# Seeding helpers (write directly via motor; bypass HTTP)
# ────────────────────────────────────────────────────────────────────
async def _seed(with_splits: bool = False, client_email: str | None = "client@example.com",
                notification_prefs: dict | None = None):
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    uid = f"TEST_mme_{uuid.uuid4().hex[:8]}"
    iid = f"inv_{uuid.uuid4().hex[:10]}"
    user_doc = {
        "user_id": uid,
        "email": f"{uid}@creator.test",
        "name": "Test Creator",
        "business_name": "Creator Studio",
        "country": "US",
        "default_currency": "USD",
        "subscription_tier": "pro",
        "crypto_address": "0x" + "a" * 40,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if notification_prefs is not None:
        user_doc["notification_prefs"] = notification_prefs
    await db.users.insert_one(user_doc)
    inv_doc = {
        "invoice_id": iid,
        "user_id": uid,
        "number": "QU-0099",
        "client_name": "Acme Corp",
        "client_email": client_email,
        "items": [{"description": "Sponsorship", "quantity": 1, "unit_price": 1000.0}],
        "subtotal": 1000.0,
        "tax_percent": 0.0,
        "tax_amount": 0.0,
        "total": 1000.0,
        "currency": "USD",
        "status": "pending_confirmation",
        "payment_tx_hash": "0x" + "f" * 64,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.invoices.insert_one(inv_doc)

    if with_splits:
        await db.collaborators.insert_many([
            {"split_id": f"sp_{uuid.uuid4().hex[:8]}", "user_id": uid,
             "name": "Editor Eve", "email": "eve@editor.test", "percent": 20.0},
            {"split_id": f"sp_{uuid.uuid4().hex[:8]}", "user_id": uid,
             "name": "Anon Andy", "email": None, "percent": 5.0},
        ])

    c.close()
    return uid, iid


async def _cleanup(uid: str, iid: str):
    c = AsyncIOMotorClient(MONGO_URL)
    db = c[DB_NAME]
    await db.users.delete_many({"user_id": uid})
    await db.invoices.delete_many({"invoice_id": iid})
    await db.collaborators.delete_many({"user_id": uid})
    await db.split_payouts.delete_many({"user_id": uid})
    await db.wallet_entries.delete_many({"user_id": uid})
    c.close()


# ────────────────────────────────────────────────────────────────────
# Tests
# ────────────────────────────────────────────────────────────────────
def test_paid_invoice_emails_creator_and_client(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(with_splits=False))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        # Exactly 2 mails: creator + client (no splits)
        assert mock_send.await_count == 2
        recipients = [call.args[0] for call in mock_send.await_args_list]
        assert f"{uid}@creator.test" in recipients
        assert "client@example.com" in recipients

        # Subject lines reflect direction
        subjects = [call.args[1] for call in mock_send.await_args_list]
        assert any("Payment received" in s for s in subjects)
        assert any("Receipt" in s for s in subjects)

        # Bodies contain the key facts
        bodies = [call.args[2] for call in mock_send.await_args_list]
        all_body = "\n".join(bodies)
        assert "QU-0099" in all_body
        assert "1000.00" in all_body
        assert "non-custodial" in all_body.lower()
    finally:
        _run(_cleanup(uid, iid))


def test_paid_invoice_sends_split_emails(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(with_splits=True))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        # creator + client + 1 collaborator with an email = 3
        # (the 2nd collaborator has no email and must be skipped)
        assert mock_send.await_count == 3
        recipients = [call.args[0] for call in mock_send.await_args_list]
        assert "eve@editor.test" in recipients
        # Verify the split mail body has the right share
        eve_call = next(c for c in mock_send.await_args_list if c.args[0] == "eve@editor.test")
        body = eve_call.args[2]
        # 20% of 1000 = 200.00
        assert "200.00" in body
        assert "20.0" in body  # percent shown
        assert "split scheduled" in body.lower()
    finally:
        _run(_cleanup(uid, iid))


def test_paid_invoice_skips_client_email_when_missing(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(with_splits=False, client_email=None))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        # Only creator is emailed; client has no email.
        assert mock_send.await_count == 1
        assert mock_send.await_args_list[0].args[0] == f"{uid}@creator.test"
    finally:
        _run(_cleanup(uid, iid))


def test_paid_invoice_is_idempotent(monkeypatch):
    """Second call against an already-paid invoice must NOT re-fire emails."""
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(with_splits=False))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        first = mock_send.await_count
        _run(invoice_engine.apply_paid_invoice(iid))  # second invocation
        assert mock_send.await_count == first  # no new emails
    finally:
        _run(_cleanup(uid, iid))


# ────────────────────────────────────────────────────────────────────
# Template smoke tests (pure-function, no I/O)
# ────────────────────────────────────────────────────────────────────
def test_payment_received_template_contains_amount_and_branding():
    from services.email import payment_received_html
    inv = {
        "number": "QU-0007", "client_name": "Acme", "total": 250.0,
        "currency": "USD", "payment_tx_hash": "0x" + "1" * 64,
    }
    html = payment_received_html(inv, "Creator Studio")
    assert "Payment received" in html
    assert "+250.00 USD" in html
    assert "QU-0007" in html
    assert "non-custodial" in html.lower()


def test_payment_receipt_template_contains_invoice_and_creator():
    from services.email import payment_receipt_html
    inv = {
        "number": "QU-0007", "client_name": "Acme", "total": 250.0,
        "currency": "USD", "payment_tx_hash": "abc",
    }
    html = payment_receipt_html(inv, "Creator Studio")
    assert "Payment confirmed" in html
    assert "QU-0007" in html
    assert "Creator Studio" in html
    assert "250.00" in html


def test_split_scheduled_template_contains_share():
    from services.email import split_scheduled_html
    inv = {"number": "QU-0007", "client_name": "Acme", "total": 1000.0, "currency": "USD"}
    split = {"name": "Eve", "email": "eve@x.com", "percent": 20.0, "amount": 200.0}
    html = split_scheduled_html(split, inv, "Creator Studio")
    assert "Eve" in html
    assert "200.00" in html
    assert "20.0" in html
    assert "QU-0007" in html


# ────────────────────────────────────────────────────────────────────
# Notification preferences gating
# ────────────────────────────────────────────────────────────────────
def test_prefs_disable_creator_money_in(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(
        with_splits=False,
        notification_prefs={"payment_received": False, "client_receipts": True, "split_scheduled": True},
    ))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        recipients = [c.args[0] for c in mock_send.await_args_list]
        # creator email must be skipped, client receipt still fires
        assert f"{uid}@creator.test" not in recipients
        assert "client@example.com" in recipients
        assert mock_send.await_count == 1
    finally:
        _run(_cleanup(uid, iid))


def test_prefs_disable_client_receipt(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(
        with_splits=False,
        notification_prefs={"payment_received": True, "client_receipts": False, "split_scheduled": True},
    ))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        recipients = [c.args[0] for c in mock_send.await_args_list]
        assert f"{uid}@creator.test" in recipients
        assert "client@example.com" not in recipients
        assert mock_send.await_count == 1
    finally:
        _run(_cleanup(uid, iid))


def test_prefs_disable_all_notifications(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(
        with_splits=True,
        notification_prefs={"payment_received": False, "client_receipts": False, "split_scheduled": False},
    ))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        # No emails at all, but invoice still applied (split payouts written).
        assert mock_send.await_count == 0
        # Verify splits + wallet still written despite emails being off.
        c = AsyncIOMotorClient(MONGO_URL); ddb = c[DB_NAME]
        payouts = _run(ddb.split_payouts.find({"user_id": uid}).to_list(10))
        wallet = _run(ddb.wallet_entries.find({"user_id": uid}).to_list(10))
        c.close()
        assert len(payouts) == 2
        assert len(wallet) == 1
    finally:
        _run(_cleanup(uid, iid))


def test_prefs_disable_split_only(monkeypatch):
    from services import invoice_engine

    mock_send = AsyncMock(return_value=None)
    monkeypatch.setattr(invoice_engine, "send_email_async", mock_send)

    uid, iid = _run(_seed(
        with_splits=True,
        notification_prefs={"payment_received": True, "client_receipts": True, "split_scheduled": False},
    ))
    try:
        _run(invoice_engine.apply_paid_invoice(iid))
        recipients = [c.args[0] for c in mock_send.await_args_list]
        assert "eve@editor.test" not in recipients
        assert mock_send.await_count == 2  # creator + client only
    finally:
        _run(_cleanup(uid, iid))
