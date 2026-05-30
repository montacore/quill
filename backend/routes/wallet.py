"""Wallet balance + recent ledger entries."""
from fastapi import APIRouter, Depends

from ..deps import current_user
from ..services.wallet import get_wallet_data

router = APIRouter(tags=["wallet"])


@router.get("/wallet")
async def wallet(user=Depends(current_user)):
    return await get_wallet_data(user["user_id"])
