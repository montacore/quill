"""Quill backend — slim FastAPI entrypoint.

All business logic lives in `routes/` and `services/`. This file only:
  • boots the FastAPI app + CORS
  • mounts the `/api` router with each modular sub-router
  • cleans up the MongoDB client on shutdown
"""
import logging

from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

from config import CORS_ORIGINS
from db import client
from routes import (
    ai,
    auth,
    billing,
    dashboard,
    health,
    invoices,
    oauth,
    payouts,
    platforms,
    profile,
    public,
    splits,
    stripe_billing,
    tax,
    tax_pack,
    wallet,
)

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("quill")

# --- App + /api router ---
app = FastAPI(title="Quill API")
api = APIRouter(prefix="/api")

# Health-check is mounted directly on /api/
api.include_router(health.router)

# Feature routers (each declares its own sub-prefix)
api.include_router(auth.router)
api.include_router(profile.router)
api.include_router(invoices.router)
api.include_router(public.router)
api.include_router(splits.router)
api.include_router(payouts.router)
api.include_router(platforms.router)
api.include_router(oauth.router)
api.include_router(wallet.router)
api.include_router(dashboard.router)
api.include_router(tax.router)
api.include_router(ai.router)
api.include_router(billing.router)
api.include_router(stripe_billing.router)
api.include_router(tax_pack.router)

app.include_router(api)

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def ensure_indexes():
    """Auto-expire user_sessions when their expires_at passes (BSON Date TTL)."""
    from db import db
    await db.user_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.user_sessions.create_index("session_token", unique=True)
    # Tax Pack: reap abandoned-checkout pre-order docs once their expires_at
    # passes. Paid pre-orders $unset this field so they are retained forever.
    await db.tax_pack_preorders.create_index("expires_at", expireAfterSeconds=0)


@app.on_event("startup")
async def start_crypto_poller():
    """Auto-confirm crypto invoices + subscription invoices via public block explorers."""
    import os
    if os.environ.get("DISABLE_CRYPTO_POLLER") == "1":
        logger.info("crypto poller disabled via DISABLE_CRYPTO_POLLER=1")
        return
    import asyncio
    from services.poller import poller_loop
    from services.sub_poller import sub_poller_loop
    app.state.poller_task = asyncio.create_task(poller_loop())
    app.state.sub_poller_task = asyncio.create_task(sub_poller_loop())


@app.on_event("shutdown")
async def shutdown_db_client():
    for attr in ("poller_task", "sub_poller_task"):
        task = getattr(app.state, attr, None)
        if task:
            task.cancel()
    client.close()
