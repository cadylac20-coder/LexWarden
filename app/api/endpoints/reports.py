import asyncio
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.deps import get_admin, get_current_user, require_user
from app.config import settings
from app.db.models import ContractReportDocument, ReportSummary
from app.db.turso import Database
from app.services.pdf_service import build_report_pdf

logger = logging.getLogger(__name__)
router = APIRouter()


def _require_db():
    if not Database.connected:
        raise HTTPException(status_code=503, detail="Database subsystem offline.")


@router.get("/reports", response_model=List[ReportSummary])
async def list_reports(user_id: str = Depends(require_user)):
    """The logged-in user's own reviews (newest first)."""
    _require_db()
    try:
        rows = await Database.list_reports(user_id, limit=100)
        return [ReportSummary(**r) for r in rows]
    except Exception as e:
        logger.exception("Failed to fetch reports list")
        raise HTTPException(status_code=500, detail=f"Failed to fetch reports: {str(e)}")


@router.get("/reports/{report_id}", response_model=ContractReportDocument)
async def get_report(report_id: str, user_id: str = Depends(require_user)):
    _require_db()
    try:
        doc = await Database.get_report(report_id, user_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Report not found.")
        return ContractReportDocument(**doc)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to fetch report {report_id}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch report: {str(e)}")


@router.delete("/reports/{report_id}", status_code=204)
async def delete_report(report_id: str, user_id: str = Depends(require_user)):
    _require_db()
    try:
        if not await Database.delete_report(report_id, user_id):
            raise HTTPException(status_code=404, detail="Report not found.")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to delete report {report_id}")
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")


@router.post("/export-pdf")
async def export_pdf(request: Request, report: ContractReportDocument):
    """Turn a report (sent by the page, new or from History) into a downloadable PDF."""
    if settings.REQUIRE_LOGIN and not (await get_current_user(request) or await get_admin(request)):
        raise HTTPException(status_code=401, detail="Please log in to do that.")
    if len(report.clauses_analyzed) > 200:
        raise HTTPException(status_code=413, detail="Report is too large to export.")
    try:
        data = report.model_dump(mode="json")
        pdf_bytes = await asyncio.to_thread(build_report_pdf, data)
    except Exception as e:
        logger.exception("PDF export failed")
        raise HTTPException(status_code=500, detail=f"PDF export failed: {e}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="LexWarden-review.pdf"'},
    )
