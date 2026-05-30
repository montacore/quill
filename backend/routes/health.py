"""Health-check endpoint."""
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/")
async def root():
    return {"ok": True, "service": "lumen"}
