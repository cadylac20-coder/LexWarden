"""Admin (developer) access: read-only views of every user's reviews and sign-in history.

Safeguards: a separate login that normal accounts can never reach, a lock-out after repeated failures,
a short session, read-only access, and an audit trail of every review the admin opens.
"""
import hmac
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from slowapi import Limiter

from app.api.deps import ADMIN_COOKIE, ADMIN_PREFIX, admin_enabled, get_admin, require_admin
from app.api.events import client_ip, record_login_event
from app.config import settings
from app.db.models import ContractReportDocument
from app.db.turso import Database
from app.services import auth_service as auth

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=client_ip)

LOCK_FAILURES = 5          # failed admin logins ...
LOCK_MINUTES = 10          # ... within this many minutes lock admin login
EVENTS = {"register", "login_ok", "login_failed", "login_locked", "logout", "account_deleted", "admin_login_failed"}


class AdminLogin(BaseModel):
    user_id: str = ""
    password: str = ""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"


def _need_ready():
    # When admin access is not configured it simply does not exist
    if not admin_enabled() or not Database.connected:
        raise HTTPException(status_code=404, detail="Not found.")


async def _audit(request: Request, admin: str, action: str, target_user=None, target_id=None):
    try:
        await Database.admin_log_add(_now().isoformat(), admin, action, target_user, target_id, client_ip(request))
    except Exception:
        logger.warning("Could not write the admin audit log")


@router.get("/admin/me")
async def admin_me(request: Request):
    admin = await get_admin(request)
    return {"admin_enabled": admin_enabled(), "is_admin": bool(admin), "admin_id": admin}


@router.post("/admin/login")
@limiter.limit("20/minute")
async def admin_login(request: Request, response: Response, body: AdminLogin):
    _need_ready()
    since = (_now() - timedelta(minutes=LOCK_MINUTES)).isoformat()
    if await Database.count_events_since("admin_login_failed", since) >= LOCK_FAILURES:
        raise HTTPException(status_code=429, detail=f"Too many failed admin logins. Try again in {LOCK_MINUTES} minutes.")

    same_id = hmac.compare_digest(auth.normalise_user_id(body.user_id).encode(),
                                  auth.normalise_user_id(settings.ADMIN_USER).encode())
    same_pw = hmac.compare_digest(body.password.encode(), settings.ADMIN_PASSWORD.encode())
    if not (same_id and same_pw):
        await record_login_event(request, None, "admin_login_failed")
        raise HTTPException(status_code=401, detail="Incorrect admin id or password.")

    admin_id = auth.normalise_user_id(settings.ADMIN_USER)
    token, token_hash = auth.new_session_token()
    expires = _now() + timedelta(hours=settings.ADMIN_SESSION_HOURS)
    await Database.create_session(token_hash, ADMIN_PREFIX + admin_id, _now().isoformat(), expires.isoformat())
    response.set_cookie(ADMIN_COOKIE, token, max_age=settings.ADMIN_SESSION_HOURS * 3600, path="/",
                        httponly=True, secure=_is_https(request), samesite="strict")
    await _audit(request, admin_id, "login")
    return {"admin_id": admin_id}


@router.post("/admin/logout")
async def admin_logout(request: Request, response: Response):
    admin = await get_admin(request)
    token = request.cookies.get(ADMIN_COOKIE)
    if token and Database.connected:
        try:
            await Database.delete_session(auth.hash_token(token))
        except Exception:
            logger.warning("Could not delete admin session")
    if admin:
        await _audit(request, admin, "logout")
    response.delete_cookie(ADMIN_COOKIE, path="/", httponly=True, secure=_is_https(request), samesite="strict")
    return {"ok": True}


@router.get("/admin/stats")
async def admin_stats(admin: str = Depends(require_admin)):
    return await Database.admin_stats((_now() - timedelta(hours=24)).isoformat())


@router.get("/admin/users")
async def admin_users(search: str = "", limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                      admin: str = Depends(require_admin)):
    return await Database.admin_list_users(search.strip()[:64], limit, offset)


@router.get("/admin/reviews")
async def admin_reviews(user: str = "", limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                        admin: str = Depends(require_admin)):
    return await Database.admin_list_reports(auth.normalise_user_id(user) or None, limit, offset)


@router.get("/admin/reviews/{report_id}")
async def admin_review(report_id: str, request: Request, admin: str = Depends(require_admin)):
    found = await Database.admin_get_report(report_id)
    if not found:
        raise HTTPException(status_code=404, detail="Review not found.")
    doc, owner = found
    await _audit(request, admin, "view_review", owner, report_id)   # every review the admin opens is recorded
    return {"owner": owner, "report": ContractReportDocument(**doc).model_dump(mode="json", by_alias=True)}


@router.get("/admin/logins")
async def admin_logins(user: str = "", event: str = "", days: int = Query(30, ge=1, le=365),
                       limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                       admin: str = Depends(require_admin)):
    if event and event not in EVENTS:
        raise HTTPException(status_code=400, detail="Unknown event type.")
    since = (_now() - timedelta(days=days)).isoformat()
    return await Database.list_login_events(auth.normalise_user_id(user) or None, event or None, since, limit, offset)


@router.get("/admin/audit")
async def admin_audit(limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                      admin: str = Depends(require_admin)):
    return await Database.admin_log_list(limit, offset)
