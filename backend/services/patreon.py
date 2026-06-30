"""Patreon integration service (creator/platform-owner mode).

Uses the four env credentials to talk to Patreon API v2 on behalf of the
platform owner. Automatically refreshes the access token when expired and
persists the rotated tokens to MongoDB so they survive container restarts.

Env vars:
    PATREON_CLIENT_ID
    PATREON_CLIENT_SECRET
    PATREON_CREATOR_ACCESS_TOKEN    (initial seed)
    PATREON_CREATOR_REFRESH_TOKEN   (initial seed)

Mongo collection:
    patreon_creator_tokens          (single doc with _id="owner")
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from db import db

logger = logging.getLogger("quill.patreon")

PATREON_TOKEN_URL = "https://www.patreon.com/api/oauth2/token"
PATREON_API = "https://www.patreon.com/api/oauth2/v2"

# Refresh access token if it expires within this many seconds.
_REFRESH_BUFFER_SECONDS = 60

# Patreon access tokens live ~31 days; assume 30 days from issue when we
# don't get an `expires_in` back so we err on the safe side.
_DEFAULT_TOKEN_TTL_SECONDS = 30 * 24 * 3600


def _is_configured() -> bool:
    return bool(
        os.environ.get("PATREON_CLIENT_ID")
        and os.environ.get("PATREON_CLIENT_SECRET")
        and os.environ.get("PATREON_CREATOR_ACCESS_TOKEN")
        and os.environ.get("PATREON_CREATOR_REFRESH_TOKEN")
    )


async def _load_tokens() -> dict[str, Any]:
    """Return the current owner tokens, seeding from env on first call."""
    doc = await db.patreon_creator_tokens.find_one({"_id": "owner"})
    if doc:
        return doc

    seed = {
        "_id": "owner",
        "access_token": os.environ["PATREON_CREATOR_ACCESS_TOKEN"],
        "refresh_token": os.environ["PATREON_CREATOR_REFRESH_TOKEN"],
        # Pessimistic expiry: treat the seed token as about to expire so the
        # first real API call triggers a refresh and we get a fresh window.
        "expires_at": datetime.now(timezone.utc) + timedelta(seconds=_REFRESH_BUFFER_SECONDS + 1),
        "updated_at": datetime.now(timezone.utc),
    }
    await db.patreon_creator_tokens.insert_one(seed)
    return seed


async def _persist_tokens(access_token: str, refresh_token: str, expires_in: int) -> None:
    await db.patreon_creator_tokens.update_one(
        {"_id": "owner"},
        {
            "$set": {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "expires_at": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
                "updated_at": datetime.now(timezone.utc),
            }
        },
        upsert=True,
    )


async def _refresh() -> str:
    """Use the stored refresh_token to get a new access_token. Returns new access_token."""
    tokens = await _load_tokens()
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            PATREON_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": tokens["refresh_token"],
                "client_id": os.environ["PATREON_CLIENT_ID"],
                "client_secret": os.environ["PATREON_CLIENT_SECRET"],
            },
        )
    if r.status_code != 200:
        logger.error("patreon refresh failed: %s %s", r.status_code, r.text[:200])
        raise RuntimeError(f"Patreon token refresh failed ({r.status_code})")
    body = r.json()
    new_access = body["access_token"]
    new_refresh = body.get("refresh_token") or tokens["refresh_token"]
    expires_in = int(body.get("expires_in") or _DEFAULT_TOKEN_TTL_SECONDS)
    await _persist_tokens(new_access, new_refresh, expires_in)
    logger.info("patreon tokens refreshed; next expiry in %ss", expires_in)
    return new_access


async def _get_access_token() -> str:
    tokens = await _load_tokens()
    expires_at = tokens.get("expires_at")
    if isinstance(expires_at, datetime):
        cutoff = datetime.now(timezone.utc) + timedelta(seconds=_REFRESH_BUFFER_SECONDS)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at > cutoff:
            return tokens["access_token"]
    return await _refresh()


async def _get(path: str) -> dict[str, Any]:
    """GET a Patreon API v2 endpoint with the owner's bearer token.

    Retries once after a forced refresh on 401.
    """
    async def call(token: str) -> httpx.Response:
        async with httpx.AsyncClient(timeout=30) as client:
            return await client.get(
                f"{PATREON_API}/{path.lstrip('/')}",
                headers={"Authorization": f"Bearer {token}"},
            )

    token = await _get_access_token()
    r = await call(token)
    if r.status_code == 401:
        # Forced refresh + retry once
        token = await _refresh()
        r = await call(token)
    if r.status_code != 200:
        logger.warning("patreon GET %s -> %s %s", path, r.status_code, r.text[:200])
        raise RuntimeError(f"Patreon API {r.status_code}: {r.text[:120]}")
    return r.json()


# ── Public helpers ──────────────────────────────────────────────────────────

async def fetch_identity() -> dict[str, Any]:
    """Owner's user record + linked campaign."""
    return await _get(
        "identity?include=campaign"
        "&fields%5Buser%5D=email,full_name,is_creator,vanity,image_url"
        "&fields%5Bcampaign%5D=patron_count,is_monthly,creation_name,pledge_url,show_earnings,vanity,published_at"
    )


async def fetch_campaign_members(campaign_id: str, page_size: int = 200) -> list[dict[str, Any]]:
    """Single-page (up to page_size) of members with pledge data.

    For owners with >page_size patrons we'd follow pagination cursors; not
    needed for v1 ship.
    """
    data = await _get(
        f"campaigns/{campaign_id}/members"
        f"?fields%5Bmember%5D=patron_status,currently_entitled_amount_cents,"
        f"will_pay_amount_cents,campaign_lifetime_support_cents,last_charge_status"
        f"&page%5Bcount%5D={page_size}"
    )
    return data.get("data", [])


async def fetch_owner_stats() -> dict[str, Any]:
    """One-call summary for the dashboard: identity + monthly income.

    Returns:
        {
          "configured": bool,
          "creator_name": str,
          "vanity": str,
          "patron_count": int,
          "monthly_income_cents": int,
          "monthly_income_usd": float,
          "active_patrons": int,
          "lifetime_support_cents": int,
          "campaign_id": str,
          "pledge_url": str,
          "fetched_at": iso str,
        }
    """
    if not _is_configured():
        return {"configured": False}

    identity = await fetch_identity()
    user_attr = (identity.get("data") or {}).get("attributes") or {}
    included = identity.get("included") or []
    campaign = next((x for x in included if x.get("type") == "campaign"), None)

    out: dict[str, Any] = {
        "configured": True,
        "creator_name": user_attr.get("full_name") or "",
        "vanity": (campaign or {}).get("attributes", {}).get("vanity") or user_attr.get("vanity") or "",
        "patron_count": (campaign or {}).get("attributes", {}).get("patron_count") or 0,
        "campaign_id": (campaign or {}).get("id") or "",
        "pledge_url": (campaign or {}).get("attributes", {}).get("pledge_url") or "",
        "monthly_income_cents": 0,
        "monthly_income_usd": 0.0,
        "active_patrons": 0,
        "lifetime_support_cents": 0,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

    campaign_id: Optional[str] = out["campaign_id"]
    if campaign_id:
        try:
            members = await fetch_campaign_members(campaign_id)
            monthly = 0
            lifetime = 0
            active = 0
            for m in members:
                a = m.get("attributes") or {}
                if a.get("patron_status") == "active_patron":
                    monthly += a.get("currently_entitled_amount_cents") or 0
                    active += 1
                lifetime += a.get("campaign_lifetime_support_cents") or 0
            out["monthly_income_cents"] = monthly
            out["monthly_income_usd"] = round(monthly / 100, 2)
            out["active_patrons"] = active
            out["lifetime_support_cents"] = lifetime
        except Exception as e:  # noqa: BLE001 — surface, don't crash the route
            logger.warning("patreon members fetch failed: %s", e)
            out["members_error"] = str(e)[:120]

    return out
