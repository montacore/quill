"""Creator-facing invoice routes."""
import asyncio
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Request, Depends, Response

from db import db
from deps import current_user
from models import Invoice, InvoiceCreate
from routes.billing import FREE_MAX_INVOICES_PER_MONTH
from services.email import invoice_html, send_email_async
from services.invoice_engine import apply_paid_invoice, calc_invoice_totals
from services.pdf import pdf_filename, render_invoice_pdf
from utils import iso, now_utc, serialize_doc

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.post("")
async def create_invoice(payload: InvoiceCreate, user=Depends(current_user)):
    # Free-tier gating: limit to N invoices per calendar month.
    if (user.get("subscription_tier") or "free") == "free":
        now = datetime.now(timezone.utc)
        month_start = iso(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))
        month_count = await db.invoices.count_documents(
            {"user_id": user["user_id"], "created_at": {"$gte": month_start}}
        )
        if month_count >= FREE_MAX_INVOICES_PER_MONTH:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Free plan limit reached ({FREE_MAX_INVOICES_PER_MONTH} invoices / month). "
                    "Upgrade to Pro for unlimited invoices."
                ),
            )
    subtotal, tax_amount, total = calc_invoice_totals(payload.items, payload.tax_percent)
    count = await db.invoices.count_documents({"user_id": user["user_id"]})
    invoice_id = f"inv_{uuid.uuid4().hex[:10]}"
    number = f"INV-{(count + 1):04d}"
    inv = Invoice(
        invoice_id=invoice_id,
        user_id=user["user_id"],
        number=number,
        client_name=payload.client_name,
        client_email=payload.client_email,
        items=payload.items,
        currency=payload.currency,
        tax_percent=payload.tax_percent,
        notes=payload.notes,
        due_date=payload.due_date,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total=total,
    ).model_dump()
    inv["created_at"] = iso(inv["created_at"])
    await db.invoices.insert_one(inv)
    return serialize_doc(inv)


@router.get("")
async def list_invoices(user=Depends(current_user)):
    docs = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.get("/{invoice_id}")
async def get_invoice(invoice_id: str, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    return serialize_doc(inv)


@router.get("/{invoice_id}/pdf")
async def download_invoice_pdf(invoice_id: str, user=Depends(current_user)):
    """Render an invoice to a downloadable PDF (creator-auth)."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0}) or {}
    pdf_bytes = await asyncio.to_thread(render_invoice_pdf, serialize_doc(inv), creator)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{pdf_filename(inv)}"'},
    )


@router.delete("/{invoice_id}")
async def delete_invoice(invoice_id: str, user=Depends(current_user)):
    res = await db.invoices.delete_one({"invoice_id": invoice_id, "user_id": user["user_id"]})
    return {"deleted": res.deleted_count}


@router.post("/{invoice_id}/send")
async def send_invoice(invoice_id: str, request: Request, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    body = await request.json() if await request.body() else {}
    origin = body.get("origin_url") or str(request.headers.get("origin", "")).rstrip("/")
    payment_url = f"{origin}/pay/{invoice_id}"
    await send_email_async(
        inv["client_email"],
        f"Invoice {inv['number']} from {user['name']}",
        invoice_html(inv, payment_url, user["name"]),
    )
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"status": "sent", "sent_at": iso(now_utc())}},
    )
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    return serialize_doc(inv)


@router.post("/{invoice_id}/remind")
async def remind_invoice(invoice_id: str, request: Request, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    body = await request.json() if await request.body() else {}
    origin = body.get("origin_url") or str(request.headers.get("origin", "")).rstrip("/")
    payment_url = f"{origin}/pay/{invoice_id}"
    subject = f"Reminder: Invoice {inv['number']} is awaiting payment"
    await send_email_async(inv["client_email"], subject, invoice_html(inv, payment_url, user["name"]))
    return {"ok": True}


@router.post("/{invoice_id}/confirm-payment")
async def confirm_payment(invoice_id: str, user=Depends(current_user)):
    """Creator action: confirm that the crypto payment landed. Marks invoice paid + triggers splits/wallet/fee."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    if inv["status"] == "paid":
        return {"ok": True, "status": "paid"}
    await apply_paid_invoice(invoice_id)
    return {"ok": True, "status": "paid"}


@router.post("/{invoice_id}/verify-onchain")
async def verify_onchain(invoice_id: str, user=Depends(current_user)):
    """Creator action: poll the block explorer right now for this invoice's tx hash.

    On a successful confirmation, the invoice is auto-marked paid (same code
    path as the background poller). On failure, returns the explorer's
    reported status so the creator can debug or fall back to manual confirm.
    """
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    from services.poller import verify_invoice_once
    result = await verify_invoice_once(invoice_id)
    return result
