"""Google OAuth 2.0 — user-consent flow for YouTube + profile.

Flow:
  1. Authenticated frontend hits GET /api/oauth/google/start  (auth via session cookie)
     → server records `oauth_states` row {state -> user_id} (10-min TTL)
     → 302 to Google consent screen
  2. Google redirects browser to GET /api/oauth/google/callback?code=...&state=...
     → server validates state, exchanges code for tokens, fetches userinfo +
       channel metadata, upserts `platform_connections.youtube` doc on user
     → 302 back to {APP_BASE_URL}/platforms?connected=youtube

Tokens are stored server-side only — never sent to the browser.
"""
import os
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import RedirectResponse

from db import db
from deps import current_user
from utils import iso, now_utc

router = APIRouter(prefix="/oauth", tags=["oauth"])

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
APP_BASE_URL = os.environ.get("APP_BASE_URL", "").rstrip("/")
REDIRECT_URI = f"{APP_BASE_URL}/api/oauth/google/callback"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
YOUTUBE_CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels"

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def _ensure_configured():
    if not (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET and APP_BASE_URL):
        raise HTTPException(500, "Google OAuth is not configured on the server")


@router.get("/google/start")
async def google_oauth_start(user=Depends(current_user)):
    """Authenticated entry point — returns the consent URL for the frontend
    to redirect into. (We return JSON instead of an HTTP redirect so the
    fetch() call from the SPA can handle it without CORS preflight issues.)"""
    _ensure_configured()
    state = secrets.token_urlsafe(32)
    await db.oauth_states.insert_one({
        "state": state,
        "user_id": user["user_id"],
        "provider": "google",
        "created_at": iso(now_utc()),
        "expires_at": iso(now_utc() + timedelta(minutes=10)),
    })
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",       # we want a refresh_token
        "include_granted_scopes": "true",
        "prompt": "consent",            # force refresh_token even on re-link
        "state": state,
    }
    return {"url": f"{GOOGLE_AUTH_URL}?{urlencode(params)}"}


@router.get("/google/callback")
async def google_oauth_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    """Google → here. Browser-facing redirect endpoint."""
    _ensure_configured()
    if error:
        return RedirectResponse(f"{APP_BASE_URL}/platforms?error={error}")
    if not code or not state:
        return RedirectResponse(f"{APP_BASE_URL}/platforms?error=missing_code")

    state_doc = await db.oauth_states.find_one({"state": state, "provider": "google"})
    if not state_doc:
        return RedirectResponse(f"{APP_BASE_URL}/platforms?error=invalid_state")
    # one-shot: drop the state row so a code can't be replayed
    await db.oauth_states.delete_one({"state": state})

    user_id = state_doc["user_id"]

    # ── Exchange code for tokens
    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if token_resp.status_code != 200:
            return RedirectResponse(f"{APP_BASE_URL}/platforms?error=token_exchange_failed")
        tokens = token_resp.json()
        access_token = tokens.get("access_token")
        refresh_token = tokens.get("refresh_token")
        expires_in = int(tokens.get("expires_in", 3600))

        # ── Fetch basic profile
        ui = await client.get(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
        userinfo = ui.json() if ui.status_code == 200 else {}

        # ── Fetch the user's primary YouTube channel
        ch = await client.get(
            YOUTUBE_CHANNEL_URL,
            params={"part": "snippet,statistics", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        channel_data = ch.json() if ch.status_code == 200 else {}

    channel_id = None
    channel_title = None
    subscriber_count = None
    view_count = None
    video_count = None
    items = channel_data.get("items") or []
    if items:
        item = items[0]
        channel_id = item.get("id")
        channel_title = (item.get("snippet") or {}).get("title")
        stats = item.get("statistics") or {}
        subscriber_count = int(stats.get("subscriberCount", 0)) if stats.get("subscriberCount") else None
        view_count = int(stats.get("viewCount", 0)) if stats.get("viewCount") else None
        video_count = int(stats.get("videoCount", 0)) if stats.get("videoCount") else None

    expires_at = iso(now_utc() + timedelta(seconds=max(60, expires_in - 60)))

    update_doc = {
        "user_id": user_id,
        "platform": "youtube",
        "handle": channel_title or userinfo.get("email"),
        "connected_at": iso(now_utc()),
        # Token storage (server-only — never serialized to frontend)
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_expires_at": expires_at,
        # Channel snapshot (safe to surface)
        "channel_id": channel_id,
        "channel_title": channel_title,
        "subscriber_count": subscriber_count,
        "view_count": view_count,
        "video_count": video_count,
        # Profile info
        "google_email": userinfo.get("email"),
        "google_name": userinfo.get("name"),
        "google_picture": userinfo.get("picture"),
        "last_synced_at": iso(now_utc()),
    }
    await db.platform_connections.update_one(
        {"user_id": user_id, "platform": "youtube"},
        {"$set": update_doc},
        upsert=True,
    )

    return RedirectResponse(f"{APP_BASE_URL}/platforms?connected=youtube")


@router.post("/google/disconnect")
async def google_oauth_disconnect(user=Depends(current_user)):
    """Drop stored tokens + channel snapshot. (Does not revoke the grant on
    Google's side — user can do that from their Google account settings.)"""
    await db.platform_connections.delete_one({"user_id": user["user_id"], "platform": "youtube"})
    return {"ok": True}
