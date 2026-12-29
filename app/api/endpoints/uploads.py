import asyncio
import logging
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.services.ocr_service import OCRService
from app.services.vector_service import VectorService
from app.services.llm_service import LLMService, NON_SUBSTANTIVE, MAX_PROFILE_CHARS
from app.api.deps import get_current_user
from app.config import settings
from app.services import reference_service
from app.data.playbooks import PERSPECTIVES, PLAYBOOKS
from app.db.turso import Database
from app.db.models import ContractReportDocument, ClauseReport

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_CLAUSES = 40      # keeps one request fast enough for Render
CONCURRENCY = 4       # requests running at the same time
VALID_DOC_TYPES = {"auto", *PLAYBOOKS}
VALID_PERSPECTIVES = {"auto", *PERSPECTIVES}
VALID_OUTPUTS = {"review_and_summary", "review", "summary"}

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

def _profile_fields(profile, raw_text: str) -> dict:
    """Document-profile fields to store in the report."""
    if profile is None:
        return {}
    at_a_glance = list(getattr(profile, "at_a_glance", []) or [])
    if getattr(profile, "brief_summary", None) and len(raw_text) > MAX_PROFILE_CHARS:
        at_a_glance.append("Note: the document is very long, so this summary covers only its first part.")
    return dict(
        doc_type=profile.doc_type,
        doc_type_label=profile.doc_type_label,
        parties=profile.parties,
        party_a=profile.party_a,
        party_b=profile.party_b,
        reviewing_as=profile.reviewing_as,
        governing_law=profile.governing_law,
        summary=profile.summary,
        key_terms=profile.key_terms,
        missing_protections=profile.missing_protections,
        brief_summary=getattr(profile, "brief_summary", None),
        at_a_glance=at_a_glance,
    )


async def _save_report(report_doc: ContractReportDocument, user_id):
    """Only logged-in users get their reviews saved. Guests keep results in their own browser only."""
    if not user_id:
        return
    if Database.connected:
        try:
            payload = report_doc.model_dump(exclude_none=True)
            report_doc.id = await Database.insert_report(payload, user_id)
        except Exception as db_err:
            logger.warning(f"Report analysed but could not be saved: {db_err}")
    else:
        logger.warning("Turso unavailable - report not persisted.")


@router.post("/analyze-contract", response_model=ContractReportDocument)
@limiter.limit("10/minute")
async def analyze_contract(
    request: Request,
    file: UploadFile = File(...),
    doc_type: str = Form("auto"),
    perspective: str = Form("auto"),
    output: str = Form("review_and_summary"),
    vector_service: VectorService = Depends(get_vector_service),
    llm_service: LLMService = Depends(get_llm_service),
):
    user_id = await get_current_user(request)
    if settings.REQUIRE_LOGIN and not user_id:
        raise HTTPException(status_code=401, detail="Please log in to analyse documents.")
    filename = file.filename or ""
    doc_type = doc_type if doc_type in VALID_DOC_TYPES else "auto"
    perspective = perspective if perspective in VALID_PERSPECTIVES else "auto"
    output = output if output in VALID_OUTPUTS else "review_and_summary"
    include_summary = output != "review"
    ext = "." + filename.lower().split(".")[-1] if "." in filename else ""

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. LexWarden accepts: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    try:
        file_bytes = await file.read()
        raw_text = await OCRService.extract_text(file_bytes, filename=filename)

        # "Summary only": no clause-by-clause review, just the profile and plain-English summary
        if output == "summary":
            if not raw_text.strip():
                raise HTTPException(status_code=422, detail="No readable text could be found in the document.")
            profile = await asyncio.to_thread(llm_service.profile_document, raw_text, doc_type, perspective, True)
            report_doc = ContractReportDocument(
                filename=filename, overall_status="SUMMARY ONLY", clauses_analyzed=[],
                **_profile_fields(profile, raw_text),
            )
            await _save_report(report_doc, user_id)
            return report_doc

        chunks = OCRService.chunk_text(raw_text)

        if not chunks:
            raise HTTPException(
                status_code=422,
                detail="No readable legal clauses could be parsed from the document."
            )

        notice = None
        if len(chunks) > MAX_CLAUSES:
            logger.warning(f"{len(chunks)} clauses found; analysing the first {MAX_CLAUSES}.")
            notice = (f"This document has {len(chunks)} clauses. Only the first {MAX_CLAUSES} were reviewed, "
                      f"so anything after that point has not been checked.")
            chunks = chunks[:MAX_CLAUSES]

        semaphore = asyncio.Semaphore(CONCURRENCY)

        async def limited(fn, *args):
            async with semaphore:
                return await asyncio.to_thread(fn, *args)

        # Stage 1: profile the whole document (type, parties, law, key terms, missing protections).
        # Runs at the same time as the Pinecone lookups. If it fails, we carry on without it.
        def build_profile():
            try:
                return llm_service.profile_document(raw_text, doc_type, perspective, include_summary)
            except Exception as profile_err:
                logger.warning(f"Document profiling failed, continuing without it: {profile_err}")
                return None

        profile_task = asyncio.create_task(asyncio.to_thread(build_profile))
        baselines = await asyncio.gather(
            *(limited(vector_service.find_similar_safe_clause, c) for c in chunks)
        )
        profile = await profile_task

        # Reference material from the approved websites only (empty if not set up or unavailable)
        ref_type = profile.doc_type if profile else (doc_type if doc_type in PLAYBOOKS else "other")
        try:
            references = await reference_service.get_references(ref_type)
        except Exception as ref_err:
            logger.warning(f"Reference lookup failed, continuing without it: {ref_err}")
            references = []
        refs_by_id = {r["id"]: r for r in references}

        # Stage 2: review the clauses in the context of that profile.
        # Several clauses go into ONE Gemini request, so a long contract needs only a handful of requests
        # (the free plan allows just 15 per minute). Results are put back in document order.
        def to_report(chunk: str, baseline: tuple, a) -> ClauseReport:
            cited, seen_urls = [], set()
            for sid in a.sources_used:
                r = refs_by_id.get(sid)
                if r and r["url"] not in seen_urls:   # ids the AI invented are dropped
                    seen_urls.add(r["url"])
                    cited.append({"title": r["title"], "url": r["url"], "domain": r["domain"], "topic": r["topic"]})
            return ClauseReport(
                scanned_clause=chunk,
                risk_level=a.risk_level,
                explanation=a.explanation,
                suggested_revision=a.suggested_revision,
                similarity_score=baseline[1],
                issue_title=a.issue_title,
                problematic_text=a.problematic_text,
                who_it_favours=a.who_it_favours,
                favours=a.favours,
                references=cited,
                practical_impact=a.practical_impact,
            )

        size = max(1, settings.CLAUSES_PER_REQUEST)
        groups = [list(range(i, min(i + size, len(chunks)))) for i in range(0, len(chunks), size)]

        def review_group(indexes: list) -> list:
            items = [(chunks[i], baselines[i][0]) for i in indexes]
            got = llm_service.assess_clauses_batch(items, profile, perspective, references)
            reports = []
            for n, i in enumerate(indexes, 1):
                a = got.get(n)
                if a is None:   # the AI skipped this one: review it on its own
                    logger.warning(f"Clause {i + 1} missing from batch result; reviewing it separately.")
                    a = llm_service.assess_clause_risk(chunks[i], baselines[i][0], profile, perspective, references)
                reports.append(to_report(chunks[i], baselines[i], a))
            return reports

        grouped = await asyncio.gather(*(limited(review_group, g) for g in groups))
        results = [r for g in grouped for r in g]
        # Drop page headers, titles and bare headings the AI flagged as non-substantive
        analyzed_clauses = [r for r in results if (r.issue_title or "").strip().lower() != NON_SUBSTANTIVE.lower()]
        if not analyzed_clauses:
            raise HTTPException(status_code=422, detail="No substantive legal clauses were found in the document.")
        has_red_flags = any(c.risk_level == "RED" for c in analyzed_clauses)

        report_doc = ContractReportDocument(
            filename=filename,
            overall_status="RISKY (RED FLAGS)" if has_red_flags else "COMPLIANT",
            clauses_analyzed=analyzed_clauses,
            notice=notice,
            **_profile_fields(profile, raw_text),
        )
        await _save_report(report_doc, user_id)

        return report_doc

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error during contract analysis pipeline")
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")
