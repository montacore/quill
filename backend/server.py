"""CreatorPay backend - main FastAPI application."""
from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Cookie, Depends, Header
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone, timedelta
import os
import logging
import uuid
import asyncio
import httpx
import resend

from emergentintegrations.payments.stripe.checkout import (
    StripeCheckout,
    CheckoutSessionRequest,
)
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# --- DB ---
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("creatorpay")

# --- App & router ---
app = FastAPI(title="CreatorPay API")
api = APIRouter(prefix="/api")

# --- Configure Resend ---
resend.api_key = os.environ.get("RESEND_API_KEY")
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev")
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY")
STRIPE_API_KEY = os.environ.get("STRIPE_API_KEY", "sk_test_emergent")

# ============================================================
# Models
# ============================================================
class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    business_name: Optional[str] = None
    country: Optional[str] = "US"
    kyc_status: str = "pending"  # pending | verified | rejected
    default_currency: str = "USD"
    crypto_address: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class InvoiceItem(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float = 0.0


class Invoice(BaseModel):
    invoice_id: str
    user_id: str
    number: str
    client_name: str
    client_email: EmailStr
    items: List[InvoiceItem]
    currency: str = "USD"
    tax_percent: float = 0.0
    notes: Optional[str] = ""
    due_date: Optional[str] = None
    status: str = "draft"  # draft | sent | paid | overdue | cancelled
    accept_crypto: bool = False
    subtotal: float = 0.0
    tax_amount: float = 0.0
    total: float = 0.0
    sent_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    payment_session_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Collaborator(BaseModel):
    split_id: str
    user_id: str
    name: str
    email: EmailStr
    role: Optional[str] = "Collaborator"
    percent: float
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Payout(BaseModel):
    payout_id: str
    user_id: str
    amount: float
    currency: str
    method: str  # bank | crypto | wallet
    rail: str  # ach | wire | usdc | usdt
    status: str = "pending"  # pending | processing | completed | failed
    fee: float = 0.0
    destination: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformConnection(BaseModel):
    user_id: str
    platform: str  # youtube | twitch | stripe
    connected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    handle: Optional[str] = None
    last_synced_at: Optional[datetime] = None


# ============================================================
# Helpers
# ============================================================
def now_utc():
    return datetime.now(timezone.utc)


def iso(dt: Optional[datetime]):
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def serialize_doc(doc: dict) -> dict:
    """Strip _id; convert datetime fields to ISO."""
    if not doc:
        return doc
    doc.pop("_id", None)
    for k, v in list(doc.items()):
        if isinstance(v, datetime):
            doc[k] = iso(v)
    return doc


async def current_user(
    request: Request,
    session_token: Optional[str] = Cookie(default=None),
    authorization: Optional[str] = Header(default=None),
) -> dict:
    """Get current user from session_token cookie or Authorization header."""
    token = session_token
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    sess = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not sess:
        raise HTTPException(status_code=401, detail="Invalid session")
    exp = sess.get("expires_at")
    if isinstance(exp, str):
        exp = datetime.fromisoformat(exp)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now_utc():
        raise HTTPException(status_code=401, detail="Session expired")
    user = await db.users.find_one({"user_id": sess["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return serialize_doc(user)


def calc_invoice_totals(items: List[InvoiceItem], tax_percent: float):
    subtotal = round(sum(i.quantity * i.unit_price for i in items), 2)
    tax_amount = round(subtotal * (tax_percent / 100.0), 2)
    total = round(subtotal + tax_amount, 2)
    return subtotal, tax_amount, total


async def send_email_async(to: str, subject: str, html: str):
    """Send email via Resend without blocking event loop."""
    try:
        params = {"from": SENDER_EMAIL, "to": [to], "subject": subject, "html": html}
        result = await asyncio.to_thread(resend.Emails.send, params)
        return result
    except Exception as e:
        logger.warning(f"Email send failed to {to}: {e}")
        return None


def invoice_html(inv: dict, payment_url: str, creator_name: str) -> str:
    items_rows = "".join(
        f"<tr><td style='padding:8px;border-bottom:1px solid #262626;color:#a1a1aa'>{it['description']}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['quantity']}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['unit_price']:.2f}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['quantity']*it['unit_price']:.2f}</td></tr>"
        for it in inv["items"]
    )
    return f"""
    <div style="background:#0A0A0A;padding:32px;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#fff">
      <div style="max-width:600px;margin:0 auto;background:#121212;border:1px solid #262626;padding:32px">
        <div style="font-size:11px;letter-spacing:0.2em;color:#71717a;text-transform:uppercase">CreatorPay Invoice</div>
        <h1 style="font-size:32px;margin:8px 0 24px;color:#fff">Invoice {inv['number']}</h1>
        <p style="color:#a1a1aa">From <strong style="color:#fff">{creator_name}</strong></p>
        <p style="color:#a1a1aa">To <strong style="color:#fff">{inv['client_name']}</strong></p>
        <table style="width:100%;border-collapse:collapse;margin-top:24px">
          <thead><tr>
            <th style="text-align:left;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Item</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Qty</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Price</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Total</th>
          </tr></thead>
          <tbody>{items_rows}</tbody>
        </table>
        <div style="margin-top:24px;text-align:right;font-family:monospace">
          <div style="color:#a1a1aa">Subtotal: {inv['subtotal']:.2f} {inv['currency']}</div>
          <div style="color:#a1a1aa">Tax: {inv['tax_amount']:.2f} {inv['currency']}</div>
          <div style="color:#fff;font-size:24px;margin-top:8px">Total: {inv['total']:.2f} {inv['currency']}</div>
        </div>
        <div style="margin-top:32px;text-align:center">
          <a href="{payment_url}" style="display:inline-block;background:#fff;color:#0A0A0A;padding:14px 28px;text-decoration:none;font-weight:600;border-radius:6px">Pay Invoice</a>
        </div>
        <p style="margin-top:24px;color:#71717a;font-size:12px">Powered by CreatorPay — the financial hub built for creators.</p>
      </div>
    </div>
    """


# ============================================================
# Auth
# ============================================================
@api.post("/auth/session")
async def exchange_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    async with httpx.AsyncClient(timeout=15.0) as http:
        r = await http.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id},
        )
        if r.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid Emergent session")
        data = r.json()
    email = data["email"]
    name = data.get("name", email)
    picture = data.get("picture")
    session_token = data["session_token"]

    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one({"user_id": user_id}, {"$set": {"name": name, "picture": picture}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        u = User(user_id=user_id, email=email, name=name, picture=picture).model_dump()
        u["created_at"] = iso(u["created_at"])
        await db.users.insert_one(u)
        # seed sample collaborators? no, keep clean.

    expires_at = now_utc() + timedelta(days=7)
    await db.user_sessions.insert_one(
        {"user_id": user_id, "session_token": session_token, "expires_at": iso(expires_at)}
    )
    response.set_cookie(
        key="session_token",
        value=session_token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
    )
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    return {"user": serialize_doc(user), "session_token": session_token}


@api.get("/auth/me")
async def get_me(user=Depends(current_user)):
    return user


@api.post("/auth/logout")
async def logout(response: Response, session_token: Optional[str] = Cookie(default=None)):
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}


# ============================================================
# Profile / KYC
# ============================================================
class ProfileUpdate(BaseModel):
    business_name: Optional[str] = None
    country: Optional[str] = None
    default_currency: Optional[str] = None
    crypto_address: Optional[str] = None
    kyc_status: Optional[str] = None


@api.put("/profile")
async def update_profile(payload: ProfileUpdate, user=Depends(current_user)):
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": update})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return serialize_doc(u)


@api.post("/profile/kyc")
async def submit_kyc(user=Depends(current_user)):
    """Simulated KYC verification (auto-approve for demo)."""
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"kyc_status": "verified"}})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return serialize_doc(u)


# ============================================================
# Invoices
# ============================================================
class InvoiceCreate(BaseModel):
    client_name: str
    client_email: EmailStr
    items: List[InvoiceItem]
    currency: str = "USD"
    tax_percent: float = 0.0
    notes: Optional[str] = ""
    due_date: Optional[str] = None
    accept_crypto: bool = False


@api.post("/invoices")
async def create_invoice(payload: InvoiceCreate, user=Depends(current_user)):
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
        accept_crypto=payload.accept_crypto,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total=total,
    ).model_dump()
    inv["created_at"] = iso(inv["created_at"])
    await db.invoices.insert_one(inv)
    return serialize_doc(inv)


@api.get("/invoices")
async def list_invoices(user=Depends(current_user)):
    docs = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@api.get("/invoices/{invoice_id}")
async def get_invoice(invoice_id: str, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    return serialize_doc(inv)


@api.delete("/invoices/{invoice_id}")
async def delete_invoice(invoice_id: str, user=Depends(current_user)):
    res = await db.invoices.delete_one({"invoice_id": invoice_id, "user_id": user["user_id"]})
    return {"deleted": res.deleted_count}


@api.post("/invoices/{invoice_id}/send")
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


@api.post("/invoices/{invoice_id}/remind")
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


# ============================================================
# Public invoice + Stripe checkout
# ============================================================
@api.get("/public/invoices/{invoice_id}")
async def public_invoice(invoice_id: str):
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    inv = serialize_doc(inv)
    return {
        "invoice": inv,
        "creator": {"name": creator["name"], "picture": creator.get("picture"), "business_name": creator.get("business_name")},
    }


class CheckoutRequest(BaseModel):
    origin_url: str


@api.post("/public/invoices/{invoice_id}/checkout")
async def create_checkout(invoice_id: str, payload: CheckoutRequest, request: Request):
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    if inv["status"] == "paid":
        raise HTTPException(400, "Invoice already paid")

    # Build webhook URL from this request
    host_url = str(request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)

    origin = payload.origin_url.rstrip("/")
    success_url = f"{origin}/pay/{invoice_id}/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{origin}/pay/{invoice_id}"

    amount = float(inv["total"])
    # currency - stripe expects lowercase
    currency = inv["currency"].lower()
    payment_methods = ["card", "crypto"] if inv.get("accept_crypto") else ["card"]
    if "crypto" in payment_methods:
        currency = "usd"

    session_req = CheckoutSessionRequest(
        amount=amount,
        currency=currency,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "invoice_id": invoice_id,
            "user_id": inv["user_id"],
            "source": "creatorpay_invoice",
        },
        payment_methods=payment_methods,
    )
    session = await stripe_checkout.create_checkout_session(session_req)

    # Save pending transaction
    tx = {
        "session_id": session.session_id,
        "invoice_id": invoice_id,
        "user_id": inv["user_id"],
        "amount": amount,
        "currency": currency,
        "status": "initiated",
        "payment_status": "unpaid",
        "metadata": {"invoice_id": invoice_id, "user_id": inv["user_id"]},
        "created_at": iso(now_utc()),
        "updated_at": iso(now_utc()),
    }
    await db.payment_transactions.insert_one(tx)
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"payment_session_id": session.session_id}},
    )
    return {"url": session.url, "session_id": session.session_id}


@api.get("/payments/status/{session_id}")
async def get_payment_status(session_id: str, request: Request):
    host_url = str(request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    status = await stripe_checkout.get_checkout_status(session_id)
    # Idempotently update
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if tx and tx["payment_status"] != "paid" and status.payment_status == "paid":
        await _apply_paid_invoice(tx["invoice_id"], session_id, status.amount_total, status.currency)
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"status": status.status, "payment_status": status.payment_status, "updated_at": iso(now_utc())}},
    )
    return {
        "status": status.status,
        "payment_status": status.payment_status,
        "amount_total": status.amount_total,
        "currency": status.currency,
    }


async def _apply_paid_invoice(invoice_id: str, session_id: str, amount_cents: int, currency: str):
    """Mark invoice paid and apply revenue splits."""
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    if not inv or inv["status"] == "paid":
        return
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": {"status": "paid", "paid_at": iso(now_utc())}},
    )
    # Apply splits — record a split_payout entry per collaborator
    splits = await db.collaborators.find({"user_id": inv["user_id"]}, {"_id": 0}).to_list(100)
    amount = amount_cents / 100.0 if amount_cents else float(inv["total"])
    fee_pct = 0.015  # CreatorPay platform fee 1.5%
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
    # Wallet credit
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
    # notify creator
    creator = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
    if creator:
        await send_email_async(
            creator["email"],
            f"Payment received — Invoice {inv['number']}",
            f"<div style='font-family:sans-serif;background:#0A0A0A;color:#fff;padding:32px'>"
            f"<h2 style='color:#10B981'>Payment Received</h2>"
            f"<p>Your invoice <strong>{inv['number']}</strong> has been paid by {inv['client_name']}.</p>"
            f"<p>Net to wallet: <strong>{net:.2f} {inv['currency']}</strong> (platform fee {platform_fee:.2f})</p>"
            f"<p style='color:#71717a;font-size:12px'>— CreatorPay</p></div>",
        )


@api.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    body = await request.body()
    sig = request.headers.get("Stripe-Signature", "")
    host_url = str(request.base_url).rstrip("/")
    webhook_url = f"{host_url}/api/webhook/stripe"
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    try:
        evt = await stripe_checkout.handle_webhook(body, sig)
    except Exception as e:
        logger.warning(f"webhook decode failed: {e}")
        return {"ok": False}
    if evt.payment_status == "paid":
        invoice_id = (evt.metadata or {}).get("invoice_id")
        if invoice_id:
            await _apply_paid_invoice(invoice_id, evt.session_id, 0, "")
    return {"ok": True}


# ============================================================
# Splits / Collaborators
# ============================================================
class SplitCreate(BaseModel):
    name: str
    email: EmailStr
    role: Optional[str] = "Collaborator"
    percent: float


@api.get("/splits")
async def list_splits(user=Depends(current_user)):
    docs = await db.collaborators.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(100)
    payouts = await db.split_payouts.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return {"collaborators": [serialize_doc(d) for d in docs], "history": [serialize_doc(p) for p in payouts]}


@api.post("/splits")
async def create_split(payload: SplitCreate, user=Depends(current_user)):
    # Validate total <= 100
    existing = await db.collaborators.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(100)
    total = sum(float(c["percent"]) for c in existing) + payload.percent
    if total > 100:
        raise HTTPException(400, f"Total splits would exceed 100% (currently {total:.1f}%)")
    c = Collaborator(
        split_id=f"split_{uuid.uuid4().hex[:10]}",
        user_id=user["user_id"],
        name=payload.name,
        email=payload.email,
        role=payload.role,
        percent=payload.percent,
    ).model_dump()
    c["created_at"] = iso(c["created_at"])
    await db.collaborators.insert_one(c)
    return serialize_doc(c)


@api.delete("/splits/{split_id}")
async def delete_split(split_id: str, user=Depends(current_user)):
    r = await db.collaborators.delete_one({"split_id": split_id, "user_id": user["user_id"]})
    return {"deleted": r.deleted_count}


# ============================================================
# Wallet & Payouts
# ============================================================
@api.get("/wallet")
async def wallet(user=Depends(current_user)):
    entries = await db.wallet_entries.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(2000)
    payouts = await db.payouts.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(500)
    balances: Dict[str, float] = {}
    for e in entries:
        c = e["currency"]
        balances[c] = balances.get(c, 0.0) + (float(e["amount"]) if e["type"] == "credit" else -float(e["amount"]))
    for p in payouts:
        if p["status"] in ("pending", "processing", "completed"):
            c = p["currency"]
            balances[c] = balances.get(c, 0.0) - float(p["amount"])
    balances = {k: round(v, 2) for k, v in balances.items()}
    return {"balances": balances, "recent_entries": [serialize_doc(e) for e in entries[-20:][::-1]]}


class PayoutRequest(BaseModel):
    amount: float
    currency: str = "USD"
    method: str = "bank"  # bank | crypto
    rail: str = "ach"  # ach | wire | usdc | usdt
    destination: Optional[str] = None


@api.post("/payouts")
async def create_payout(payload: PayoutRequest, user=Depends(current_user)):
    # Compute available balance
    w = await wallet(user)
    available = w["balances"].get(payload.currency, 0.0)
    if payload.amount > available:
        raise HTTPException(400, f"Insufficient balance: {available:.2f} {payload.currency}")
    fee_table = {"ach": 0.50, "wire": 4.00, "usdc": 0.30, "usdt": 0.30}
    fee = fee_table.get(payload.rail, 1.0)
    p = Payout(
        payout_id=f"po_{uuid.uuid4().hex[:10]}",
        user_id=user["user_id"],
        amount=payload.amount,
        currency=payload.currency,
        method=payload.method,
        rail=payload.rail,
        fee=fee,
        status="processing",
        destination=payload.destination,
    ).model_dump()
    p["created_at"] = iso(p["created_at"])
    await db.payouts.insert_one(p)
    return serialize_doc(p)


@api.get("/payouts")
async def list_payouts(user=Depends(current_user)):
    docs = await db.payouts.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


# ============================================================
# Platform Sync (mocked but realistic)
# ============================================================
SYNC_TEMPLATES = {
    "youtube": {"label": "YouTube", "base": 2400, "variance": 0.35},
    "twitch": {"label": "Twitch", "base": 1100, "variance": 0.55},
    "stripe": {"label": "Stripe", "base": 3200, "variance": 0.25},
}


@api.get("/platforms")
async def list_platforms(user=Depends(current_user)):
    conns = await db.platform_connections.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(20)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).sort("period", 1).to_list(1000)
    return {"connections": [serialize_doc(c) for c in conns], "revenue": [serialize_doc(r) for r in revenue]}


class ConnectPlatform(BaseModel):
    platform: str
    handle: Optional[str] = None


@api.post("/platforms/connect")
async def connect_platform(payload: ConnectPlatform, user=Depends(current_user)):
    if payload.platform not in SYNC_TEMPLATES:
        raise HTTPException(400, "Unsupported platform")
    await db.platform_connections.update_one(
        {"user_id": user["user_id"], "platform": payload.platform},
        {"$set": {
            "user_id": user["user_id"],
            "platform": payload.platform,
            "handle": payload.handle,
            "connected_at": iso(now_utc()),
        }},
        upsert=True,
    )
    return {"ok": True}


@api.post("/platforms/disconnect")
async def disconnect_platform(payload: ConnectPlatform, user=Depends(current_user)):
    await db.platform_connections.delete_one({"user_id": user["user_id"], "platform": payload.platform})
    await db.platform_revenue.delete_many({"user_id": user["user_id"], "platform": payload.platform})
    return {"ok": True}


@api.post("/platforms/sync")
async def sync_platforms(user=Depends(current_user)):
    """Generate realistic monthly revenue for each connected platform (sandbox data)."""
    import random
    conns = await db.platform_connections.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(20)
    now = now_utc()
    generated = []
    for c in conns:
        tpl = SYNC_TEMPLATES.get(c["platform"])
        if not tpl:
            continue
        # last 6 months
        for i in range(6):
            month = (now.replace(day=1) - timedelta(days=30 * i)).strftime("%Y-%m")
            existing = await db.platform_revenue.find_one(
                {"user_id": user["user_id"], "platform": c["platform"], "period": month},
                {"_id": 0},
            )
            if existing:
                continue
            base = tpl["base"]
            jitter = base * tpl["variance"] * (random.random() - 0.5)
            growth = base * (0.05 * (5 - i))  # slight upward trend
            amount = round(base + jitter + growth, 2)
            entry = {
                "user_id": user["user_id"],
                "platform": c["platform"],
                "period": month,
                "amount": amount,
                "currency": "USD",
                "recorded_at": iso(now_utc()),
            }
            await db.platform_revenue.insert_one(entry)
            # also add a wallet credit for this revenue (sandbox)
            await db.wallet_entries.insert_one({
                "entry_id": f"we_{uuid.uuid4().hex[:10]}",
                "user_id": user["user_id"],
                "type": "credit",
                "source": f"{c['platform']}_revenue",
                "amount": amount,
                "fee": 0,
                "currency": "USD",
                "period": month,
                "created_at": iso(now_utc()),
            })
            generated.append(entry)
        await db.platform_connections.update_one(
            {"user_id": user["user_id"], "platform": c["platform"]},
            {"$set": {"last_synced_at": iso(now_utc())}},
        )
    return {"synced": len(generated)}


# ============================================================
# Dashboard
# ============================================================
@api.get("/dashboard")
async def dashboard(user=Depends(current_user)):
    invoices = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    wallet_data = await wallet(user)

    total_paid = sum(float(i["total"]) for i in invoices if i.get("status") == "paid")
    pending_amount = sum(float(i["total"]) for i in invoices if i.get("status") in ("sent", "overdue"))
    pending_count = sum(1 for i in invoices if i.get("status") in ("sent", "overdue"))
    platform_total = sum(float(r["amount"]) for r in revenue)

    # Revenue by month (last 6 months) — combine invoice paid + platforms
    from collections import defaultdict
    by_month = defaultdict(lambda: defaultdict(float))
    now = now_utc()
    for i in range(5, -1, -1):
        month = (now.replace(day=1) - timedelta(days=30 * i)).strftime("%Y-%m")
        by_month[month]["YouTube"] = 0
        by_month[month]["Twitch"] = 0
        by_month[month]["Stripe"] = 0
        by_month[month]["Invoices"] = 0
    for r in revenue:
        label = r["platform"].capitalize()
        if r["period"] in by_month:
            by_month[r["period"]][label] += float(r["amount"])
    for inv in invoices:
        if inv.get("status") == "paid" and inv.get("paid_at"):
            try:
                paid = datetime.fromisoformat(inv["paid_at"])
                m = paid.strftime("%Y-%m")
                if m in by_month:
                    by_month[m]["Invoices"] += float(inv["total"])
            except Exception:
                pass
    months_sorted = sorted(by_month.keys())
    chart = [{"month": m, **by_month[m]} for m in months_sorted]

    # next payout estimate (sum of wallet)
    next_payout = sum(wallet_data["balances"].values())

    return {
        "kpis": {
            "total_earnings": round(total_paid + platform_total, 2),
            "pending_amount": round(pending_amount, 2),
            "pending_count": pending_count,
            "next_payout": round(next_payout, 2),
            "platform_total": round(platform_total, 2),
        },
        "wallet": wallet_data,
        "chart": chart,
        "recent_invoices": [serialize_doc(i) for i in invoices[:5]],
    }


# ============================================================
# Tax Summary
# ============================================================
@api.get("/tax/summary")
async def tax_summary(user=Depends(current_user), year: Optional[int] = None):
    y = year or now_utc().year
    invoices = await db.invoices.find({"user_id": user["user_id"], "status": "paid"}, {"_id": 0}).to_list(1000)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    inv_total = 0.0
    plat_totals: Dict[str, float] = {}
    for inv in invoices:
        if inv.get("paid_at"):
            try:
                if datetime.fromisoformat(inv["paid_at"]).year == y:
                    inv_total += float(inv["total"])
            except Exception:
                pass
    for r in revenue:
        try:
            ry = int(r["period"].split("-")[0])
            if ry == y:
                plat_totals[r["platform"]] = plat_totals.get(r["platform"], 0) + float(r["amount"])
        except Exception:
            pass
    gross = inv_total + sum(plat_totals.values())
    return {
        "year": y,
        "invoice_revenue": round(inv_total, 2),
        "platform_revenue": {k: round(v, 2) for k, v in plat_totals.items()},
        "gross_total": round(gross, 2),
        "estimated_tax_25pct": round(gross * 0.25, 2),
        "estimated_se_tax_15_3pct": round(gross * 0.153, 2),
    }


# ============================================================
# AI (Claude Sonnet 4.5)
# ============================================================
@api.post("/ai/followup/{invoice_id}")
async def ai_followup(invoice_id: str, user=Depends(current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "user_id": user["user_id"]}, {"_id": 0})
    if not inv:
        raise HTTPException(404, "Invoice not found")
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"followup-{invoice_id}",
        system_message=(
            "You are a friendly, professional invoice follow-up assistant for creators. "
            "Write a short polite email (max 120 words). Plain text. No subject line. "
            "Tone: warm, confident, never desperate."
        ),
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    msg = UserMessage(
        text=(
            f"Draft a follow-up email from {user['name']} to {inv['client_name']} ({inv['client_email']}) "
            f"about invoice {inv['number']} totaling {inv['total']:.2f} {inv['currency']}, "
            f"due {inv.get('due_date') or 'soon'}. Current status: {inv['status']}. "
            f"Mention they can pay easily through the link in the original email."
        )
    )
    try:
        text = await chat.send_message(msg)
    except Exception as e:
        logger.error(f"AI followup failed: {e}")
        raise HTTPException(500, "AI service unavailable")
    return {"draft": text}


@api.post("/ai/forecast")
async def ai_forecast(user=Depends(current_user)):
    invoices = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(500)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(500)
    # Build a compact summary
    paid_total = sum(float(i["total"]) for i in invoices if i.get("status") == "paid")
    pending_total = sum(float(i["total"]) for i in invoices if i.get("status") in ("sent", "overdue"))
    by_platform: Dict[str, float] = {}
    for r in revenue:
        by_platform[r["platform"]] = by_platform.get(r["platform"], 0) + float(r["amount"])

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"forecast-{user['user_id']}",
        system_message=(
            "You are CreatorPay's revenue analyst. "
            "Given a creator's earnings data, write a SHORT (max 180 words) confident forecast: "
            "1) 30-day revenue projection (one number with reasoning), "
            "2) top growth lever, "
            "3) one specific tactical suggestion. "
            "Use plain text, no markdown, no headings. Speak directly to the creator ('you')."
        ),
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    msg = UserMessage(
        text=(
            f"Creator: {user['name']} ({user.get('country', 'US')}). "
            f"Paid invoice revenue total: ${paid_total:.2f}. "
            f"Pending invoices: ${pending_total:.2f}. "
            f"Platform revenue last ~6 months: {by_platform}. "
            f"Provide forecast & 1 tactical suggestion."
        )
    )
    try:
        text = await chat.send_message(msg)
    except Exception as e:
        logger.error(f"AI forecast failed: {e}")
        raise HTTPException(500, "AI service unavailable")
    return {"forecast": text}


# ============================================================
# Health
# ============================================================
@api.get("/")
async def root():
    return {"ok": True, "service": "creatorpay"}


# Wire up
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
