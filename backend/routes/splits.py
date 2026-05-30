"""Revenue-split collaborators."""
import uuid
from fastapi import APIRouter, HTTPException, Depends

from ..db import db
from ..deps import current_user
from ..models import Collaborator, SplitCreate
from ..utils import iso, serialize_doc

router = APIRouter(prefix="/splits", tags=["splits"])


@router.get("")
async def list_splits(user=Depends(current_user)):
    docs = await db.collaborators.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(100)
    payouts = await db.split_payouts.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return {"collaborators": [serialize_doc(d) for d in docs], "history": [serialize_doc(p) for p in payouts]}


@router.post("")
async def create_split(payload: SplitCreate, user=Depends(current_user)):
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


@router.delete("/{split_id}")
async def delete_split(split_id: str, user=Depends(current_user)):
    r = await db.collaborators.delete_one({"split_id": split_id, "user_id": user["user_id"]})
    return {"deleted": r.deleted_count}
