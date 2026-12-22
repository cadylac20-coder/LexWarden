import asyncio
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.services.ocr_service import OCRService
from app.services.vector_service import VectorService
from app.services.llm_service import LLMService
from app.db.turso import Database
from app.db.models import ContractReportDocument, ClauseReport

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_CLAUSES = 40      # keeps one request fast enough for Render
CONCURRENCY = 4       # clauses analysed at the same time

def get_vector_service() -> VectorService:
    try:
        return VectorService()
    except Exception as e:
        logger.exception("Could not initialise Pinecone / embedding service")
        raise HTTPException(
            status_code=503,
            detail=f"Pinecone setup problem (is the index created and seeded, and is PINECONE_INDEX_NAME correct?): {e}",
        )

def get_llm_service() -> LLMService:
    try:
        return LLMService()
    except Exception as e:
        logger.exception("Could not initialise Gemini service")
        raise HTTPException(status_code=503, detail=f"Gemini setup problem: {e}")

@router.post("/analyze-contract", response_model=ContractReportDocument)
@limiter.limit("10/minute")
async def analyze_contract(
    request: Request,
    file: UploadFile = File(...),
    vector_service: VectorService = Depends(get_vector_service),
    llm_service: LLMService = Depends(get_llm_service),
):
    filename = file.filename or ""
    ext = "." + filename.lower().split(".")[-1] if "." in filename else ""

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. LexWarden accepts: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    try:
        file_bytes = await file.read()
        raw_text = await OCRService.extract_text(file_bytes, filename=filename)
        chunks = OCRService.chunk_text(raw_text)

        if not chunks:
            raise HTTPException(
                status_code=422,
                detail="No readable legal clauses could be parsed from the document."
            )

        if len(chunks) > MAX_CLAUSES:
            logger.warning(f"{len(chunks)} clauses found; analysing the first {MAX_CLAUSES}.")
            chunks = chunks[:MAX_CLAUSES]

        semaphore = asyncio.Semaphore(CONCURRENCY)

        def analyse(chunk: str) -> ClauseReport:
            safe_baseline, similarity_score = vector_service.find_similar_safe_clause(chunk)
            assessment = llm_service.assess_clause_risk(chunk, safe_baseline)
            return ClauseReport(
                scanned_clause=chunk,
                risk_level=assessment.risk_level,
                explanation=assessment.explanation,
                suggested_revision=assessment.suggested_revision,
                similarity_score=similarity_score
            )

        async def analyse_limited(chunk: str) -> ClauseReport:
            async with semaphore:
                return await asyncio.to_thread(analyse, chunk)

        # Clauses are checked in parallel (order of results is preserved)
        analyzed_clauses = list(await asyncio.gather(*(analyse_limited(c) for c in chunks)))
        has_red_flags = any(c.risk_level == "RED" for c in analyzed_clauses)

        report_doc = ContractReportDocument(
            filename=filename,
            overall_status="RISKY (RED FLAGS)" if has_red_flags else "COMPLIANT",
            clauses_analyzed=analyzed_clauses
        )

        if Database.connected:
            try:
                payload = report_doc.model_dump(exclude_none=True)
                report_doc.id = await Database.insert_report(payload)
            except Exception as db_err:
                logger.warning(f"Report analysed but could not be saved: {db_err}")
        else:
            logger.warning("Turso unavailable - report not persisted.")

        return report_doc

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error during contract analysis pipeline")
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")
