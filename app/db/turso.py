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
            # Older databases were created without the profile column - add it once
            cols = await cls.client.execute("PRAGMA table_info(reports)")
            if "profile_json" not in [r[1] for r in cols.rows]:
                await cls.client.execute("ALTER TABLE reports ADD COLUMN profile_json TEXT")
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

    @classmethod
    async def insert_report(cls, payload: dict) -> str:
        report_id = uuid.uuid4().hex
        await cls.client.execute(
            "INSERT INTO reports (id, filename, uploaded_at, overall_status, clauses_json, profile_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                report_id,
                payload["filename"],
                payload["uploaded_at"].isoformat(),
                payload["overall_status"],
                json.dumps(payload["clauses_analyzed"]),
                json.dumps({k: payload[k] for k in PROFILE_KEYS if k in payload}),
            ],
        )
        return report_id

    @classmethod
    async def list_reports(cls, limit: int = 100) -> list[dict]:
        rs = await cls.client.execute(
            f"SELECT {COLUMNS} "
            "FROM reports ORDER BY uploaded_at DESC LIMIT ?",
            [limit],
        )
        return [cls._row_to_dict(r) for r in rs.rows]

    @classmethod
    async def get_report(cls, report_id: str) -> Optional[dict]:
        rs = await cls.client.execute(
            f"SELECT {COLUMNS} "
            "FROM reports WHERE id = ?",
            [report_id],
        )
        return cls._row_to_dict(rs.rows[0]) if rs.rows else None

    @classmethod
    async def delete_report(cls, report_id: str) -> bool:
        rs = await cls.client.execute("DELETE FROM reports WHERE id = ?", [report_id])
        return rs.rows_affected > 0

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
