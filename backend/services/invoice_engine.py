"""Invoice math + payment application."""
import uuid
from typing import List

from db import db
from models import InvoiceItem
from utils import iso, now_utc
from services.email import send_email_async


def calc_invoice_totals(items: List[InvoiceItem], tax_percent: float):
    subtotal = round(sum(i.quantity * i.unit_price for i in items), 2)
    tax_amount = round(subtotal * (tax_percent / 100.0), 2)
    total = round(subtotal + tax_amount, 2)
    return subtotal, tax_amount, total


async def apply_paid_invoice(invoice_id: str):
    """Mark invoice paid and apply revenue splits, wallet credit, platform fee."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv or inv["status"] == "paid":
        return
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"status": "paid", "paid_at": iso(now_utc())}},
    )
    splits = await db.collaborators.find({"user_id": inv["user_id"]}, {"_id": 0}).to_list(100)
    amount = float(inv["total"])
    fee_pct = 0.015  # Lumen platform fee 1.5%
    platform_fee = round(amount * fee_pct, 2)
    net = round(amount - platform_fee, 2)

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

    await db.wallet_entries.insert_one(
        {
            "entry_id": f"we_{uuid.uuid4().hex[:10]}",
            "user_id": inv["user_id"],
            "type": "credit",
            "source": "invoice_payment",
            "invoice_id": invoice_id,
            "amount": net,
            "fee": platform_fee,
            "currency": inv["currency"],
            "created_at": iso(now_utc()),
        }
    )

    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    if creator:
        await send_email_async(
            creator["email"],
            f"Payment confirmed — Invoice {inv['number']}",
            f"<div style='font-family:sans-serif;background:#0A0A0A;color:#fff;padding:32px'>"
            f"<h2 style='color:#10B981'>Payment Confirmed</h2>"
            f"<p>Your invoice <strong>{inv['number']}</strong> from {inv['client_name']} is now marked paid.</p>"
            f"<p>Net to wallet: <strong>{net:.2f} {inv['currency']}</strong> (platform fee {platform_fee:.2f})</p>"
            f"<p style='color:#71717a;font-size:12px'>— Lumen</p></div>",
        )
