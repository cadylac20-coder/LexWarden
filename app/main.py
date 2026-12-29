import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.api.endpoints import uploads, reports, auth, admin, ask, negotiate
from app.db.turso import Database
from app.services import seed_service, reference_service
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi import Request

limiter = Limiter(key_func=get_remote_address)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await Database.connect()
    # Create the Pinecone index + load the safe clauses if needed.
    # Runs in the background so the server starts answering immediately.
    async def startup_tasks():
        await asyncio.to_thread(seed_service.ensure_seeded)
        await reference_service.prefetch_all()   # approved-website references (skipped if not set up)

    seed_task = asyncio.create_task(startup_tasks())
    yield
    seed_task.cancel()
    await Database.disconnect()

app = FastAPI(
    title="LexWarden Engine Core",
    description="Automated Legal Compliance Semantic Mapping Pipeline Engine.",
    version="1.0.0",
    lifespan=lifespan
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — credentials require explicit origins, not wildcard
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", "http://localhost:8080",
        "http://127.0.0.1:3000", "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Any unexpected crash -> readable JSON (the web page can then show the real reason)
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logging.getLogger(__name__).exception("Unhandled server error")
    return JSONResponse(status_code=500, content={"detail": f"Server error: {exc}"})

# Bind Endpoints
app.include_router(uploads.router, prefix="/api/v1", tags=["Ingestion Pipeline"])
app.include_router(reports.router, prefix="/api/v1", tags=["Reports"])
app.include_router(auth.router, prefix="/api/v1", tags=["Accounts"])
app.include_router(admin.router, prefix="/api/v1", tags=["Admin"])
app.include_router(ask.router, prefix="/api/v1", tags=["Ask"])
app.include_router(negotiate.router, prefix="/api/v1", tags=["Negotiate"])

@app.get("/healthz", tags=["Diagnostics"])
def health_check():
    return {
        "status": "online",
        "database_connected": Database.connected,
        "vector_store_ready": seed_service.STATUS["ready"],
        "vector_store_message": seed_service.STATUS["message"],
        "references": reference_service.STATUS,
    }

@app.get("/admin", include_in_schema=False)
async def admin_page():
    from fastapi.responses import FileResponse
    return FileResponse(Path(__file__).resolve().parent.parent / "frontend" / "admin.html",
                        headers={"X-Robots-Tag": "noindex", "Cache-Control": "no-store"})


# Serve the web page from the same server (must stay LAST so API routes win)
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
