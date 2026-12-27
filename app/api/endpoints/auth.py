import asyncio
import hmac
import logging
import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from slowapi import Limiter

from app.api.deps import COOKIE_NAME, get_current_user, require_user
from app.api.events import client_ip, record_login_event
from app.config import settings
from app.db.turso import Database
from app.services import auth_service as auth

logger = logging.getLogger(__name__)
router = APIRouter()


_client_key = client_ip


# Generous per-address limits. The real brute-force protection is the per-account lock-out below.
limiter = Limiter(key_func=_client_key)


class AuthBody(BaseModel):
    user_id: str = ""
    password: str = ""
    invite_code: str = ""


def _need_db():
    if not Database.connected:
        raise HTTPException(status_code=503, detail="Accounts are unavailable right now (database offline).")


def _is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"


async def _start_session(request: Request, response: Response, user_id: str):
    token, token_hash = auth.new_session_token()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=settings.SESSION_DAYS)
    await Database.create_session(token_hash, user_id, now.isoformat(), expires.isoformat())
    response.set_cookie(
        COOKIE_NAME, token, max_age=settings.SESSION_DAYS * 86400, path="/",
        httponly=True, secure=_is_https(request), samesite="lax",
    )


def _clear_cookie(request: Request, response: Response):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=_is_https(request), samesite="lax")


@router.get("/auth/me")
async def me(request: Request):
    """Who is logged in, plus what the login screen needs to know."""
    user_id = await get_current_user(request)
    display = None
    if user_id:
        user = await Database.get_user(user_id)
        display = user["display_id"] if user else None
    return {
        "logged_in": bool(display),
        "user_id": display,
        "require_login": settings.REQUIRE_LOGIN,
        "invite_required": bool(settings.INVITE_CODE),
        "accounts_available": Database.connected,
    }


@router.post("/auth/register")
@limiter.limit("10/hour")
async def register(request: Request, response: Response, body: AuthBody):
    _need_db()
    if settings.INVITE_CODE and not hmac.compare_digest(body.invite_code.encode(), settings.INVITE_CODE.encode()):
        raise HTTPException(status_code=403, detail="A valid invite code is required to create an account.")
    problem = auth.validate_credentials(body.user_id, body.password)
    if problem:
        raise HTTPException(status_code=400, detail=problem)

    user_id = auth.normalise_user_id(body.user_id)
    if settings.ADMIN_USER.strip() and user_id == auth.normalise_user_id(settings.ADMIN_USER):
        raise HTTPException(status_code=409, detail="That user id is already taken.")   # reserved for the admin
    password_hash = await asyncio.to_thread(auth.hash_password, body.password)
    created = await Database.create_user(
        user_id, body.user_id.strip(), password_hash, datetime.now(timezone.utc).isoformat())
    if not created:
        raise HTTPException(status_code=409, detail="That user id is already taken.")
    await _start_session(request, response, user_id)
    await record_login_event(request, user_id, "register")
    return {"user_id": body.user_id.strip()}


@router.post("/auth/login")
@limiter.limit("30/minute")
async def login(request: Request, response: Response, body: AuthBody):
    _need_db()
    wrong = HTTPException(status_code=401, detail="Incorrect user id or password.")
    if len(body.password) > auth.MAX_PASSWORD or not body.user_id.strip():
        raise wrong

    user_id = auth.normalise_user_id(body.user_id)
    user = await Database.get_user(user_id)
    now = datetime.now(timezone.utc)

    if user and user["locked_until"]:
        until = datetime.fromisoformat(user["locked_until"])
        if until > now:
            minutes = max(1, math.ceil((until - now).total_seconds() / 60))
            await record_login_event(request, user_id, "login_locked")
            raise HTTPException(status_code=429,
                                detail=f"Too many failed attempts. Try again in {minutes} minute(s).")

    # A missing user is checked against a dummy hash so timing does not reveal which ids exist
    stored = user["password_hash"] if user else auth.DUMMY_HASH
    ok = await asyncio.to_thread(auth.verify_password, body.password, stored)

    if not user or not ok:
        if user:
            attempts = user["failed_attempts"] + 1
            locked_until = None
            if attempts >= auth.MAX_FAILED_LOGINS:
                locked_until = (now + timedelta(minutes=auth.LOCKOUT_MINUTES)).isoformat()
                attempts = 0
            await Database.set_login_state(user_id, attempts, locked_until)
        # Only real accounts are named in the history, so a password typed into the id box is never stored
        await record_login_event(request, user_id if user else None, "login_failed")
        raise wrong

    if user["failed_attempts"] or user["locked_until"]:
        await Database.set_login_state(user_id, 0, None)
    await Database.purge_expired_sessions(now.isoformat())
    try:
        await Database.purge_login_events((now - timedelta(days=settings.LOGIN_HISTORY_DAYS)).isoformat())
    except Exception:
        logger.warning("Could not purge old login records")
    await _start_session(request, response, user_id)
    await record_login_event(request, user_id, "login_ok")
    return {"user_id": user["display_id"]}


@router.post("/auth/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE_NAME)
    who = await get_current_user(request)
    if who:
        await record_login_event(request, who, "logout")
    if token and Database.connected:
        try:
            await Database.delete_session(auth.hash_token(token))
        except Exception:
            logger.warning("Could not delete session on logout")
    _clear_cookie(request, response)
    return {"ok": True}


@router.post("/auth/delete-account")
@limiter.limit("10/hour")
async def delete_account(request: Request, response: Response, body: AuthBody):
    """Deletes the account, every saved review and every login. Needs the password again."""
    user_id = await require_user(request)
    user = await Database.get_user(user_id)
    if not user or len(body.password) > auth.MAX_PASSWORD or not await asyncio.to_thread(
            auth.verify_password, body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect password.")
    await Database.delete_user(user_id)
    await record_login_event(request, user_id, "account_deleted")   # the only trace kept after deletion
    _clear_cookie(request, response)
    return {"deleted": True}
