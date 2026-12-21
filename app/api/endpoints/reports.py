import logging
from typing import List

from fastapi import APIRouter, HTTPException

from app.db.turso import Database
from app.db.models import ContractReportDocument

logger = logging.getLogger(__name__)
router = APIRouter()


def _require_db():
    if not Database.connected:
        raise HTTPException(status_code=503, detail="Database subsystem offline.")


@router.get("/reports", response_model=List[ContractReportDocument])
async def list_reports():
    _require_db()
    try:
        rows = await Database.list_reports(limit=100)
        return [ContractReportDocument(**r) for r in rows]
    except Exception as e:
        logger.exception("Failed to fetch reports list")
        raise HTTPException(status_code=500, detail=f"Failed to fetch reports: {str(e)}")


@router.get("/reports/{report_id}", response_model=ContractReportDocument)
async def get_report(report_id: str):
    _require_db()
    try:
        doc = await Database.get_report(report_id)
        if not doc:
            raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
        return ContractReportDocument(**doc)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to fetch report {report_id}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch report: {str(e)}")


@router.delete("/reports/{report_id}", status_code=204)
async def delete_report(report_id: str):
    _require_db()
    try:
        if not await Database.delete_report(report_id):
            raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to delete report {report_id}")
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")
