"""Unauthenticated public invoice routes (payer-facing)."""
import asyncio

from fastapi import APIRouter, HTTPException, Response

from db import db
from models import MarkSentRequest
from services.email import send_email_async
from services.pdf import pdf_filename, render_invoice_pdf
from utils import iso, now_utc, serialize_doc

router = APIRouter(prefix="/public/invoices", tags=["public"])


@router.get("/{invoice_id}")
async def public_invoice(invoice_id: str):
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    inv = serialize_doc(inv)
    return {
        "invoice": inv,
        "creator": {
            "name": creator["name"],
            "picture": creator.get("picture"),
            "business_name": creator.get("business_name"),
            "crypto_address": creator.get("crypto_address") or "",
            "subscription_tier": creator.get("subscription_tier") or "free",
            # Branding (rendered by themed public invoice + PDF)
            "tax_id": creator.get("tax_id"),
            "brand_color": creator.get("brand_color"),
            "logo_url": creator.get("logo_url"),
            "invoice_theme": creator.get("invoice_theme") or "mono",
        },
    }


@router.get("/{invoice_id}/pdf")
async def public_invoice_pdf(invoice_id: str):
    """Public, unauthenticated PDF download — clients use this from their email link."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0}) or {}
    pdf_bytes = await asyncio.to_thread(render_invoice_pdf, serialize_doc(inv), creator)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{pdf_filename(inv)}"'},
    )


@router.post("/{invoice_id}/mark-sent")
async def mark_payment_sent(invoice_id: str, payload: MarkSentRequest):
    """Payer claims they have sent funds. Moves invoice to pending_confirmation."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    if inv["status"] == "paid":
        raise HTTPException(400, "Invoice already paid")
    if inv["status"] == "pending_confirmation":
        return {"ok": True, "status": "pending_confirmation"}

    tx_hash = (payload.tx_hash or "").strip() or None
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {
            "status": "pending_confirmation",
            "payment_sent_at": iso(now_utc()),
            "payment_tx_hash": tx_hash,
        }},
    )
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    if creator:
        tx_html = (
            f"<p>Transaction hash: <code style='background:#1a1a1a;padding:2px 6px;border-radius:4px'>{tx_hash}</code></p>"
            if tx_hash else ""
        )
        await send_email_async(
            creator["email"],
            f"Payment marked sent — Invoice {inv['number']}",
            f"<div style='font-family:sans-serif;background:#0A0A0A;color:#fff;padding:32px'>"
            f"<h2 style='color:#F59E0B'>Awaiting your confirmation</h2>"
            f"<p>{inv['client_name']} marked invoice <strong>{inv['number']}</strong> as paid.</p>"
            f"<p>Amount: <strong>{float(inv['total']):.2f} {inv['currency']}</strong></p>"
            f"{tx_html}"
            f"<p>Verify the transfer landed in your wallet, then confirm it from the Invoices page.</p>"
            f"<p style='color:#71717a;font-size:12px'>— Quill</p></div>",
        )
    return {"ok": True, "status": "pending_confirmation"}
