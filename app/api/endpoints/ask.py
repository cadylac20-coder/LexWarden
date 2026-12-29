"""Ask a question about a reviewed contract. Answers come only from that contract's clauses."""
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
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=client_ip)

MAX_QUESTION = 500
MAX_CLAUSES = 80


class QA(BaseModel):
    q: str = ""
    a: str = ""


class AskBody(BaseModel):
    report: ContractReportDocument
    question: str
    history: List[QA] = []


@router.post("/ask")
@limiter.limit("30/hour")
async def ask(request: Request, body: AskBody, llm: LLMService = Depends(get_llm_service)):
    if settings.REQUIRE_LOGIN and not (await get_current_user(request) or await get_admin(request)):
        raise HTTPException(status_code=401, detail="Please log in to ask questions.")

    question = body.question.strip()
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="Please type your question.")
    if len(question) > MAX_QUESTION:
        raise HTTPException(status_code=400, detail=f"Please keep the question under {MAX_QUESTION} characters.")
    clauses = body.report.clauses_analyzed
    if not clauses:
        raise HTTPException(status_code=400, detail="This report has no reviewed clauses to ask about. Run a full review first.")
    if len(clauses) > MAX_CLAUSES:
        raise HTTPException(status_code=413, detail="This report is too large to ask questions about.")

    history = [{"q": h.q.strip()[:MAX_QUESTION], "a": h.a.strip()[:1500]} for h in body.history[-4:] if h.q.strip() and h.a.strip()]
    try:
        result = await asyncio.to_thread(llm.answer_question, body.report.model_dump(mode="json"), question, history)
    except Exception as e:
        text = str(e).upper()
        logger.warning("Question could not be answered: %s", str(e)[:300])   # the question itself is never logged
        if "429" in text or "RESOURCE_EXHAUSTED" in text:
            raise HTTPException(status_code=429, detail="The AI service is busy or its usage limit was reached. Please try again in a minute.")
        raise HTTPException(status_code=502, detail="Could not get an answer right now. Please try again.")
    return result.model_dump()
