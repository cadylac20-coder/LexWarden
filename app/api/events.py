"""Records sign-in activity (time, account, result, address, browser). Never allowed to break a login."""
import logging
from datetime import datetime, timezone

from fastapi import Request

from app.db.turso import Database

logger = logging.getLogger(__name__)


def client_ip(request: Request) -> str:
    """Best guess of the visitor's address (behind Render's proxy the last forwarded entry is the real client)."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


async def record_login_event(request: Request, user_id, event: str):
    if not Database.connected:
        return
    try:
        await Database.record_login_event(
            datetime.now(timezone.utc).isoformat(), user_id, event,
            client_ip(request), request.headers.get("user-agent", ""))
    except Exception as e:
        logger.warning(f"Could not record login event: {e}")
