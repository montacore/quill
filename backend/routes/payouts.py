"""Payout requests against wallet balance."""
import uuid
from fastapi import APIRouter, HTTPException, Depends

from db import db
from deps import current_user
from models import Payout, PayoutRequest
from services.wallet import get_wallet_data
from utils import iso, now_utc, serialize_doc

router = APIRouter(prefix="/payouts", tags=["payouts"])


@router.post("")
async def create_payout(payload: PayoutRequest, user=Depends(current_user)):
    w = await get_wallet_data(user["user_id"])
    available = w["balances"].get(payload.currency, 0.0)
    if payload.amount > available:
        raise HTTPException(400, f"Insufficient balance: {available:.2f} {payload.currency}")
    fee_table = {"ach": 0.50, "wire": 4.00, "usdc": 0.30, "usdt": 0.30}
    fee = fee_table.get(payload.rail, 1.0)
    payout_id = f"po_{uuid.uuid4().hex[:10]}"
    p = Payout(
        payout_id=payout_id,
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

    # Ledger debit so wallet_entries is the single source of truth for balance math.
    await db.wallet_entries.insert_one({
        "entry_id": f"we_{uuid.uuid4().hex[:10]}",
        "user_id": user["user_id"],
        "type": "debit",
        "source": "payout",
        "payout_id": payout_id,
        "amount": payload.amount,
        "fee": fee,
        "currency": payload.currency,
        "created_at": iso(now_utc()),
    })
    return serialize_doc(p)


@router.get("")
async def list_payouts(user=Depends(current_user)):
    docs = await db.payouts.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]
