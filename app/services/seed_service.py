import logging
import time

from google import genai
from google.genai import types
from pinecone import Pinecone, ServerlessSpec

from app.config import settings
from app.data.safe_clauses import GOLDEN_STANDARDS

logger = logging.getLogger(__name__)

DIMENSION = 768

# Shown by /healthz so problems are visible without reading logs
STATUS = {"ready": False, "message": "not started"}


def _wait_until_ready(pc: Pinecone, name: str, timeout: int = 90):
    start = time.time()
    while time.time() - start < timeout:
        if pc.describe_index(name).status["ready"]:
            return
        time.sleep(3)
    raise TimeoutError(f"Pinecone index '{name}' was not ready after {timeout}s")


def ensure_seeded(force: bool = False) -> str:
    """Create the Pinecone index if missing and load the safe clauses if it is empty.
    Safe to run on every startup: does nothing when everything is already in place."""
    try:
        pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        name = settings.PINECONE_INDEX_NAME

        if name not in pc.list_indexes().names():
            logger.info(f"Creating Pinecone index '{name}'...")
            pc.create_index(
                name=name,
                dimension=DIMENSION,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1"),
            )
        _wait_until_ready(pc, name)

        index = pc.Index(name)
        count = index.describe_index_stats().total_vector_count
        if count >= len(GOLDEN_STANDARDS) and not force:
            msg = f"Pinecone index '{name}' already has {count} vectors."
            STATUS.update(ready=True, message=msg)
            logger.info(msg)
            return msg

        ai = genai.Client(api_key=settings.GEMINI_API_KEY)
        vectors = []
        for item in GOLDEN_STANDARDS:
            res = ai.models.embed_content(
                model=settings.EMBEDDING_MODEL,
                contents=item["text"],
                config=types.EmbedContentConfig(output_dimensionality=DIMENSION),
            )
            vectors.append({
                "id": item["id"],
                "values": res.embeddings[0].values,
                "metadata": {"clause_text": item["text"], "clause_type": item["type"]},
            })
        index.upsert(vectors=vectors)
        msg = f"Seeded {len(vectors)} safe clauses into '{name}'."
        STATUS.update(ready=True, message=msg)
        logger.info(msg)
        return msg
    except Exception as e:
        msg = f"Auto-seed failed: {e}"
        STATUS.update(ready=False, message=msg)
        logger.exception("Auto-seed failed")
        return msg
