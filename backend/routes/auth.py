"""Auth routes — Emergent Google OAuth session exchange."""
import uuid
from datetime import timedelta
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, Cookie, Depends

from db import db
from deps import current_user
from models import User
from utils import iso, now_utc, serialize_doc

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/session")
async def exchange_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    async with httpx.AsyncClient(timeout=15.0) as http:
        r = await http.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id},
        )
        if r.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid Emergent session")
        data = r.json()
    email = data["email"]
    name = data.get("name", email)
    picture = data.get("picture")
    session_token = data["session_token"]

    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one({"user_id": user_id}, {"$set": {"name": name, "picture": picture}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        u = User(user_id=user_id, email=email, name=name, picture=picture).model_dump()
        u["created_at"] = iso(u["created_at"])
        await db.users.insert_one(u)

    expires_at = now_utc() + timedelta(days=7)
    await db.user_sessions.replace_one(
        {"session_token": session_token},
        {"user_id": user_id, "session_token": session_token, "expires_at": expires_at},
        upsert=True,
    )
    response.set_cookie(
        key="session_token",
        value=session_token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
    )
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    # SECURITY: do NOT return `session_token` in the JSON body. The token lives
    # only in the httpOnly cookie set above so XSS can never read it.
    return {"user": serialize_doc(user)}


@router.get("/me")
async def get_me(user=Depends(current_user)):
    return user


@router.post("/logout")
async def logout(response: Response, session_token: Optional[str] = Cookie(default=None)):
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}
