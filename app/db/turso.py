import json
import logging
import uuid
from typing import Optional

import libsql_client

from app.config import settings

logger = logging.getLogger(__name__)

CACHE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS reference_cache (
    key TEXT PRIMARY KEY,
    fetched_at TEXT NOT NULL,
    data TEXT NOT NULL
)
"""

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    overall_status TEXT NOT NULL,
    clauses_json TEXT NOT NULL,
    profile_json TEXT
)
"""


USERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    display_id TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT
)
"""

SESSIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
)
"""


def _http_url(url: str) -> str:
    """Turso gives a libsql:// link. The HTTPS form is the most reliable
    for this client, so convert it automatically."""
    if url.startswith("libsql://"):
        return "https://" + url[len("libsql://"):]
    return url


PROFILE_KEYS = [
    "doc_type", "doc_type_label", "parties", "party_a", "party_b", "reviewing_as",
    "governing_law", "summary", "key_terms", "missing_protections", "brief_summary", "at_a_glance",
]
COLUMNS = "id, filename, uploaded_at, overall_status, clauses_json, profile_json"


class Database:
    client: Optional[libsql_client.Client] = None
    connected: bool = False

    @classmethod
    async def connect(cls):
        try:
            cls.client = libsql_client.create_client(
                url=_http_url(settings.TURSO_DATABASE_URL),
                auth_token=settings.TURSO_AUTH_TOKEN or None,
            )
            await cls.client.execute(CREATE_TABLE_SQL)
            await cls.client.execute(CACHE_TABLE_SQL)
            await cls.client.execute(USERS_TABLE_SQL)
            await cls.client.execute(SESSIONS_TABLE_SQL)
            # Older databases were created without some columns - add each one once
            cols = await cls.client.execute("PRAGMA table_info(reports)")
            have = [r[1] for r in cols.rows]
            for column in ("profile_json", "user_id", "meta_json"):
                if column not in have:
                    await cls.client.execute(f"ALTER TABLE reports ADD COLUMN {column} TEXT")
            await cls.client.execute("CREATE INDEX IF NOT EXISTS idx_reports_user ON reports (user_id, uploaded_at)")
            cls.connected = True
            logger.info("Connected to Turso database.")
        except Exception as e:
            cls.connected = False
            logger.error(f"Could not connect to Turso: {e}")

    @classmethod
    async def disconnect(cls):
        if cls.client:
            await cls.client.close()
            cls.connected = False
            logger.info("Turso connection closed.")

    @staticmethod
    def _row_to_dict(row) -> dict:
        doc = {
            "_id": row[0],
            "filename": row[1],
            "uploaded_at": row[2],
            "overall_status": row[3],
            "clauses_analyzed": json.loads(row[4]),
        }
        if row[5]:
            doc.update(json.loads(row[5]))
        return doc

    @staticmethod
    def _meta(payload: dict) -> dict:
        clauses = payload.get("clauses_analyzed", [])
        count = lambda level: sum(1 for c in clauses if c.get("risk_level") == level)
        return {
            "clause_count": len(clauses), "red": count("RED"), "yellow": count("YELLOW"), "green": count("GREEN"),
            "doc_type_label": payload.get("doc_type_label"),
        }

    @classmethod
    async def insert_report(cls, payload: dict, user_id: str) -> str:
        report_id = uuid.uuid4().hex
        await cls.client.execute(
            "INSERT INTO reports (id, filename, uploaded_at, overall_status, clauses_json, profile_json, user_id, meta_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                report_id,
                payload["filename"],
                payload["uploaded_at"].isoformat(),
                payload["overall_status"],
                json.dumps(payload["clauses_analyzed"]),
                json.dumps({k: payload[k] for k in PROFILE_KEYS if k in payload}),
                user_id,
                json.dumps(cls._meta(payload)),
            ],
        )
        return report_id

    @classmethod
    async def list_reports(cls, user_id: str, limit: int = 100) -> list[dict]:
        """Light summaries of ONE user's reports (never anyone else's)."""
        rs = await cls.client.execute(
            "SELECT id, filename, uploaded_at, overall_status, meta_json "
            "FROM reports WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT ?",
            [user_id, limit],
        )
        out = []
        for r in rs.rows:
            meta = json.loads(r[4]) if r[4] else {}
            out.append({"_id": r[0], "filename": r[1], "uploaded_at": r[2], "overall_status": r[3], **meta})
        return out

    @classmethod
    async def get_report(cls, report_id: str, user_id: str) -> Optional[dict]:
        rs = await cls.client.execute(
            f"SELECT {COLUMNS} FROM reports WHERE id = ? AND user_id = ?",
            [report_id, user_id],
        )
        return cls._row_to_dict(rs.rows[0]) if rs.rows else None

    @classmethod
    async def delete_report(cls, report_id: str, user_id: str) -> bool:
        rs = await cls.client.execute("DELETE FROM reports WHERE id = ? AND user_id = ?", [report_id, user_id])
        return rs.rows_affected > 0

    # ---- accounts and logins
    @classmethod
    async def get_user(cls, user_id: str) -> Optional[dict]:
        rs = await cls.client.execute(
            "SELECT user_id, display_id, password_hash, failed_attempts, locked_until FROM users WHERE user_id = ?",
            [user_id],
        )
        if not rs.rows:
            return None
        r = rs.rows[0]
        return {"user_id": r[0], "display_id": r[1], "password_hash": r[2],
                "failed_attempts": r[3] or 0, "locked_until": r[4]}

    @classmethod
    async def create_user(cls, user_id: str, display_id: str, password_hash: str, created_at: str) -> bool:
        """False if that user id already exists."""
        if await cls.get_user(user_id):
            return False
        try:
            await cls.client.execute(
                "INSERT INTO users (user_id, display_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
                [user_id, display_id, password_hash, created_at],
            )
        except Exception:
            if await cls.get_user(user_id):   # lost a race with another sign-up
                return False
            raise
        return True

    @classmethod
    async def set_login_state(cls, user_id: str, failed_attempts: int, locked_until: Optional[str]):
        await cls.client.execute(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE user_id = ?",
            [failed_attempts, locked_until, user_id],
        )

    @classmethod
    async def create_session(cls, token_hash: str, user_id: str, created_at: str, expires_at: str):
        await cls.client.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            [token_hash, user_id, created_at, expires_at],
        )

    @classmethod
    async def get_session(cls, token_hash: str) -> Optional[dict]:
        rs = await cls.client.execute(
            "SELECT user_id, expires_at FROM sessions WHERE token_hash = ?", [token_hash])
        return {"user_id": rs.rows[0][0], "expires_at": rs.rows[0][1]} if rs.rows else None

    @classmethod
    async def delete_session(cls, token_hash: str):
        await cls.client.execute("DELETE FROM sessions WHERE token_hash = ?", [token_hash])

    @classmethod
    async def purge_expired_sessions(cls, now_iso: str):
        await cls.client.execute("DELETE FROM sessions WHERE expires_at < ?", [now_iso])

    @classmethod
    async def delete_user(cls, user_id: str):
        """Removes the account, every saved report and every login of that user."""
        await cls.client.execute("DELETE FROM reports WHERE user_id = ?", [user_id])
        await cls.client.execute("DELETE FROM sessions WHERE user_id = ?", [user_id])
        await cls.client.execute("DELETE FROM users WHERE user_id = ?", [user_id])

    # ---- saved reference results (so the websites are not searched on every restart)
    @classmethod
    async def cache_get(cls, key: str):
        rs = await cls.client.execute("SELECT fetched_at, data FROM reference_cache WHERE key = ?", [key])
        return (rs.rows[0][0], rs.rows[0][1]) if rs.rows else None

    @classmethod
    async def cache_set(cls, key: str, fetched_at: str, data: str):
        await cls.client.execute(
            "INSERT OR REPLACE INTO reference_cache (key, fetched_at, data) VALUES (?, ?, ?)",
            [key, fetched_at, data],
        )
