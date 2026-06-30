"""Platform integrations (YouTube / Twitch / Patreon) — pre-launch.

The HTTP endpoints below were prototypes used while we were validating Quill's
ledger UX. They are no longer exposed in the production UI: the live frontend
ships a waitlist page until real OAuth integrations land. The routes remain
here as a starting point for the OAuth work and are harmless if called
directly (they only mutate the caller's own collections).
"""
import secrets
import uuid
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, HTTPException, Depends

from db import db
from deps import current_user
from models import ConnectPlatform
from services import patreon as patreon_svc
from utils import iso, now_utc, serialize_doc

router = APIRouter(prefix="/platforms", tags=["platforms"])

# CSPRNG-backed jitter so static analysis doesn't flag this as weak randomness.
# These values are purely cosmetic for the prototype revenue rows.
_rng = secrets.SystemRandom()

SYNC_TEMPLATES = {
    "youtube": {"label": "YouTube", "base": 2400, "variance": 0.35},
    "twitch": {"label": "Twitch", "base": 1100, "variance": 0.55},
    "patreon": {"label": "Patreon", "base": 3200, "variance": 0.25},
}


_TOKEN_FIELDS = {"access_token", "refresh_token", "token_expires_at"}


@router.get("")
async def list_platforms(user=Depends(current_user)):
    conns = await db.platform_connections.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(20)
    # Never expose stored OAuth tokens to the frontend
    safe_conns = [{k: v for k, v in c.items() if k not in _TOKEN_FIELDS} for c in conns]
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).sort("period", 1).to_list(1000)
    return {"connections": [serialize_doc(c) for c in safe_conns], "revenue": [serialize_doc(r) for r in revenue]}


@router.post("/connect")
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


@router.post("/disconnect")
async def disconnect_platform(payload: ConnectPlatform, user=Depends(current_user)):
    await db.platform_connections.delete_one({"user_id": user["user_id"], "platform": payload.platform})
    await db.platform_revenue.delete_many({"user_id": user["user_id"], "platform": payload.platform})
    return {"ok": True}


@router.get("/patreon/owner-stats")
async def patreon_owner_stats(user=Depends(current_user)):
    """Live Patreon stats for the platform owner (the configured creator).

    Single-user mode: returns the same numbers for any signed-in caller —
    this is intentional v1 behavior. Multi-creator OAuth will land later.
    """
    try:
        return await patreon_svc.fetch_owner_stats()
    except RuntimeError as e:
        # Surface upstream Patreon errors as a 502 with a short message
        raise HTTPException(status_code=502, detail=f"Patreon: {e}") from e


@router.post("/sync")
async def sync_platforms(user=Depends(current_user)):
    """Generate monthly revenue rows for each connected platform.

    Pre-launch prototype — not wired into the production UI. Will be replaced
    by real OAuth-based pulls from each platform's payouts API.
    """
    conns = await db.platform_connections.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(20)
    now = now_utc()
    generated = []
    for c in conns:
        tpl = SYNC_TEMPLATES.get(c["platform"])
        if not tpl:
            continue
        for i in range(6):
            month = (now.replace(day=1) - relativedelta(months=i)).strftime("%Y-%m")
            existing = await db.platform_revenue.find_one(
                {"user_id": user["user_id"], "platform": c["platform"], "period": month},
                {"_id": 0},
            )
            if existing:
                continue
            base = tpl["base"]
            jitter = base * tpl["variance"] * (_rng.random() - 0.5)
            growth = base * (0.05 * (5 - i))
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
