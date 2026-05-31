"""Wallet balance + recent ledger entries."""
from fastapi import APIRouter, Depends

from db import db
from deps import current_user
from services.wallet import get_wallet_data

router = APIRouter(tags=["wallet"])


@router.get("/wallet")
async def wallet(user=Depends(current_user)):
    return await get_wallet_data(user["user_id"])


@router.delete("/wallet/purge-legacy")
async def purge_legacy_wallet_entries(user=Depends(current_user)):
    """Self-serve cleanup of legacy fake platform-revenue rows.

    Quill used to seed synthetic YouTube/Twitch/Patreon revenue into
    `wallet_entries` (source = '<platform>_revenue') and `platform_revenue`.
    Real entries are sourced from `invoice_payment` (credits) and `payout`
    (debits) — those are NEVER touched here.
    """
    we_result = await db.wallet_entries.delete_many({
        "user_id": user["user_id"],
        "source": {"$regex": r"_revenue$"},
    })
    pr_result = await db.platform_revenue.delete_many({
        "user_id": user["user_id"],
    })
    return {
        "wallet_entries_deleted": we_result.deleted_count,
        "platform_revenue_deleted": pr_result.deleted_count,
    }
