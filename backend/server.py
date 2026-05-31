"""Lumen backend — slim FastAPI entrypoint.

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
    payouts,
    platforms,
    profile,
    public,
    splits,
    tax,
    wallet,
)

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("lumen")

# --- App + /api router ---
app = FastAPI(title="Lumen API")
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
api.include_router(wallet.router)
api.include_router(dashboard.router)
api.include_router(tax.router)
api.include_router(ai.router)
api.include_router(billing.router)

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


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
