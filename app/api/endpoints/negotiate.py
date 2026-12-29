"""Draft a short, polite email asking the other side to change one or more clauses."""
import asyncio
import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from slowapi import Limiter

from app.api.deps import get_admin, get_current_user
from app.api.endpoints.uploads import get_llm_service
from app.api.events import client_ip
from app.config import settings
from app.db.models import ContractReportDocument
from app.services.llm_service import LLMService, TONES

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=client_ip)

MAX_CLAUSES_PER_EMAIL = 8
MAX_REPORT_CLAUSES = 80


class NegotiateBody(BaseModel):
    report: ContractReportDocument
    clause_numbers: List[int]          # counted from 1, in document order
    tone: str = "polite"


@router.post("/negotiate")
@limiter.limit("30/hour")
async def negotiate(request: Request, body: NegotiateBody, llm: LLMService = Depends(get_llm_service)):
    if settings.REQUIRE_LOGIN and not (await get_current_user(request) or await get_admin(request)):
        raise HTTPException(status_code=401, detail="Please log in to draft emails.")
    if body.tone not in TONES:
        raise HTTPException(status_code=400, detail="Unknown tone.")

    clauses = body.report.clauses_analyzed
    if len(clauses) > MAX_REPORT_CLAUSES:
        raise HTTPException(status_code=413, detail="This report is too large.")
    numbers = []
    for n in body.clause_numbers:
        if n not in numbers:
            numbers.append(n)
    if not numbers:
        raise HTTPException(status_code=400, detail="Choose at least one clause.")
    if len(numbers) > MAX_CLAUSES_PER_EMAIL:
        raise HTTPException(status_code=400, detail=f"An email can cover at most {MAX_CLAUSES_PER_EMAIL} clauses.")
    if any(n < 1 or n > len(clauses) for n in numbers):
        raise HTTPException(status_code=400, detail="That clause is not in this report.")
    items = [(n, clauses[n - 1].model_dump(mode="json")) for n in numbers]
    if any(c["risk_level"] == "GREEN" for _, c in items):
        raise HTTPException(status_code=400, detail="Only red or yellow clauses need a change request.")

    try:
        draft = await asyncio.to_thread(
            llm.draft_negotiation_email, body.report.model_dump(mode="json"), items, body.tone)
    except Exception as e:
        text = str(e).upper()
        logger.warning("Email draft failed: %s", str(e)[:300])
        if "429" in text or "RESOURCE_EXHAUSTED" in text:
            raise HTTPException(status_code=429, detail="The AI service is busy or its usage limit was reached. Please try again in a minute.")
        raise HTTPException(status_code=502, detail="Could not draft the email right now. Please try again.")
    return {"subject": draft.subject, "body": draft.body, "clause_numbers": numbers}
