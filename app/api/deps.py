"""Who is making this request? (reads the login cookie)"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, Request

from app.config import settings
from app.db.turso import Database
from app.services import auth_service

COOKIE_NAME = "lw_session"
ADMIN_COOKIE = "lw_admin"
ADMIN_PREFIX = "@admin:"   # stored in sessions.user_id; normal user ids can never contain "@"


async def get_current_user(request: Request) -> Optional[str]:
    """The logged-in user's id, or None for a guest."""
    token = request.cookies.get(COOKIE_NAME)
    if not token or not Database.connected:
        return None
    try:
        token_hash = auth_service.hash_token(token)
        session = await Database.get_session(token_hash)
        if not session:
            return None
        if datetime.fromisoformat(session["expires_at"]) < datetime.now(timezone.utc):
            await Database.delete_session(token_hash)
            return None
        if session["user_id"].startswith("@"):   # admin sessions are never valid as a normal login
            return None
        return session["user_id"]
    except Exception:
        return None


def admin_enabled() -> bool:
    """Admin access exists only when an admin id and a password of at least 12 characters are configured."""
    return bool(settings.ADMIN_USER.strip()) and len(settings.ADMIN_PASSWORD) >= 12


async def get_admin(request: Request) -> Optional[str]:
    """The admin's id if this browser has a valid admin login, otherwise None."""
    token = request.cookies.get(ADMIN_COOKIE)
    if not token or not admin_enabled() or not Database.connected:
        return None
    try:
        token_hash = auth_service.hash_token(token)
        session = await Database.get_session(token_hash)
        if not session or not session["user_id"].startswith(ADMIN_PREFIX):
            return None
        if datetime.fromisoformat(session["expires_at"]) < datetime.now(timezone.utc):
            await Database.delete_session(token_hash)
            return None
        return session["user_id"][len(ADMIN_PREFIX):]
    except Exception:
        return None


async def require_admin(request: Request) -> str:
    admin = await get_admin(request)
    if not admin:
        raise HTTPException(status_code=401, detail="Admin login required.")
    return admin


async def require_user(request: Request) -> str:
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in to do that.")
    return user
