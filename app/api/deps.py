"""Who is making this request? (reads the login cookie)"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, Request

from app.db.turso import Database
from app.services import auth_service

COOKIE_NAME = "lw_session"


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
        return session["user_id"]
    except Exception:
        return None


async def require_user(request: Request) -> str:
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in to do that.")
    return user
