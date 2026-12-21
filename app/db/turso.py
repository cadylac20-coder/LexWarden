import json
import logging
import uuid
from typing import Optional

import libsql_client

from app.config import settings

logger = logging.getLogger(__name__)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    overall_status TEXT NOT NULL,
    clauses_json TEXT NOT NULL
)
"""


def _http_url(url: str) -> str:
    """Turso gives a libsql:// link. The HTTPS form is the most reliable
    for this client, so convert it automatically."""
    if url.startswith("libsql://"):
        return "https://" + url[len("libsql://"):]
    return url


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
        return {
            "_id": row[0],
            "filename": row[1],
            "uploaded_at": row[2],
            "overall_status": row[3],
            "clauses_analyzed": json.loads(row[4]),
        }

    @classmethod
    async def insert_report(cls, payload: dict) -> str:
        report_id = uuid.uuid4().hex
        await cls.client.execute(
            "INSERT INTO reports (id, filename, uploaded_at, overall_status, clauses_json) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                report_id,
                payload["filename"],
                payload["uploaded_at"].isoformat(),
                payload["overall_status"],
                json.dumps(payload["clauses_analyzed"]),
            ],
        )
        return report_id

    @classmethod
    async def list_reports(cls, limit: int = 100) -> list[dict]:
        rs = await cls.client.execute(
            "SELECT id, filename, uploaded_at, overall_status, clauses_json "
            "FROM reports ORDER BY uploaded_at DESC LIMIT ?",
            [limit],
        )
        return [cls._row_to_dict(r) for r in rs.rows]

    @classmethod
    async def get_report(cls, report_id: str) -> Optional[dict]:
        rs = await cls.client.execute(
            "SELECT id, filename, uploaded_at, overall_status, clauses_json "
            "FROM reports WHERE id = ?",
            [report_id],
        )
        return cls._row_to_dict(rs.rows[0]) if rs.rows else None

    @classmethod
    async def delete_report(cls, report_id: str) -> bool:
        rs = await cls.client.execute("DELETE FROM reports WHERE id = ?", [report_id])
        return rs.rows_affected > 0
