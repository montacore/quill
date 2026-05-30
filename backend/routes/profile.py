"""Profile + simulated KYC."""
from fastapi import APIRouter, Depends

from ..db import db
from ..deps import current_user
from ..models import ProfileUpdate
from ..utils import serialize_doc

router = APIRouter(tags=["profile"])


@router.put("/profile")
async def update_profile(payload: ProfileUpdate, user=Depends(current_user)):
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": update})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return serialize_doc(u)


@router.post("/profile/kyc")
async def submit_kyc(user=Depends(current_user)):
    """Simulated KYC verification (auto-approve for demo)."""
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"kyc_status": "verified"}})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return serialize_doc(u)
