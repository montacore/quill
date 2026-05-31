"""Invoice math + payment application."""
import uuid
from typing import List

from db import db
from models import InvoiceItem
from utils import iso, now_utc
from services.email import (
    send_email_async,
    payment_received_html,
    payment_receipt_html,
    split_scheduled_html,
)


def calc_invoice_totals(items: List[InvoiceItem], tax_percent: float):
    subtotal = round(sum(i.quantity * i.unit_price for i in items), 2)
    tax_amount = round(subtotal * (tax_percent / 100.0), 2)
    total = round(subtotal + tax_amount, 2)
    return subtotal, tax_amount, total


async def apply_paid_invoice(invoice_id: str):
    """Mark invoice paid, write the (informational) wallet ledger entry + splits,
    and dispatch money-movement notifications.

    Quill is **non-custodial** — funds never touch the platform. The wallet
    ledger is purely informational; we credit the full invoice total with
    zero platform fee. Quill monetises via native crypto SaaS subscriptions
    (Pro / Team) paid directly to platform wallets — not a take-rate.
    """
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv or inv["status"] == "paid":
        return
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"status": "paid", "paid_at": iso(now_utc())}},
    )
    # Re-read so emails reflect the just-persisted state (paid_at, tx hash, …).
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0}) or inv

    splits = await db.collaborators.find({"user_id": inv["user_id"]}, {"_id": 0}).to_list(100)
    amount = float(inv["total"])
    net = amount  # non-custodial: no platform fee deducted

    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    creator_name = (creator or {}).get("business_name") or (creator or {}).get("name") or "Your creator"
    prefs = (creator or {}).get("notification_prefs") or {}
    notify_payment_received = prefs.get("payment_received", True)
    notify_client_receipts = prefs.get("client_receipts", True)
    notify_split_scheduled = prefs.get("split_scheduled", True)

    scheduled_splits = []
    for s in splits:
        share = round(net * (float(s["percent"]) / 100.0), 2)
        await db.split_payouts.insert_one(
            {
                "split_payout_id": f"sp_{uuid.uuid4().hex[:10]}",
                "user_id": inv["user_id"],
                "invoice_id": invoice_id,
                "collaborator_id": s["split_id"],
                "collaborator_name": s["name"],
                "collaborator_email": s["email"],
                "amount": share,
                "percent": s["percent"],
                "currency": inv["currency"],
                "status": "scheduled",
                "created_at": iso(now_utc()),
            }
        )
        scheduled_splits.append({**s, "amount": share})

    await db.wallet_entries.insert_one(
        {
            "entry_id": f"we_{uuid.uuid4().hex[:10]}",
            "user_id": inv["user_id"],
            "type": "credit",
            "source": "invoice_payment",
            "invoice_id": invoice_id,
            "amount": net,
            "fee": 0.0,
            "currency": inv["currency"],
            "created_at": iso(now_utc()),
        }
    )

    # ── Money-movement notifications (respect creator prefs) ──
    # 1) Creator: money-in confirmation
    if notify_payment_received and creator and creator.get("email"):
        await send_email_async(
            creator["email"],
            f"Payment received — Invoice {inv['number']} (+{inv['total']:.2f} {inv['currency']})",
            payment_received_html(inv, creator_name),
        )
    # 2) Client: receipt
    if notify_client_receipts and inv.get("client_email"):
        await send_email_async(
            inv["client_email"],
            f"Receipt — Payment for Invoice {inv['number']} confirmed",
            payment_receipt_html(inv, creator_name),
        )
    # 3) Each collaborator: split scheduled (money-out preview)
    if notify_split_scheduled:
        for sp in scheduled_splits:
            if sp.get("email"):
                await send_email_async(
                    sp["email"],
                    f"Split scheduled — {sp['amount']:.2f} {inv['currency']} from {creator_name}",
                    split_scheduled_html(sp, inv, creator_name),
                )
