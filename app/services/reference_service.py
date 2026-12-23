"""
Looks up reference material ONLY on the approved websites in app/data/sources.py.

How it works:
  * For each checklist topic of a document type (e.g. "Limitation of liability") it runs one
    search restricted to the approved domains. The query is a fixed phrase built from the topic -
    no contract text is ever sent.
  * Results are saved in the database and reused for REFRESH_DAYS, so a cold start does not
    use up the search quota.
  * Each source gets an id (S1, S2...). The AI may cite those ids; ids it invents are ignored.
"""
import asyncio
import hashlib
import json
import logging
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlparse

from app.config import settings
from app.data.playbooks import PLAYBOOKS
from app.data.sources import REFRESH_DAYS, RESULTS_PER_TOPIC, domains_for
from app.db.turso import Database

logger = logging.getLogger(__name__)

SEARCH_URL = "https://api.tavily.com/search"
STATUS = {"enabled": bool(settings.TAVILY_API_KEY),
          "message": "ready to load" if settings.TAVILY_API_KEY else "off (no TAVILY_API_KEY set)",
          "loaded": {}}
_memory: dict = {}   # cache key -> (fetched_at datetime, refs)


def _topics(doc_type: str) -> list[str]:
    return [line.split(":")[0].strip() for line in PLAYBOOKS[doc_type]["checks"]]


def _cache_key(doc_type: str) -> str:
    fingerprint = json.dumps([sorted(domains_for(doc_type)), _topics(doc_type), RESULTS_PER_TOPIC])
    return f"{doc_type}:{hashlib.sha1(fingerprint.encode()).hexdigest()[:10]}"


def _http_search(query: str, domains: list[str]) -> list[dict]:
    body = json.dumps({
        "query": query, "include_domains": domains,
        "max_results": RESULTS_PER_TOPIC, "search_depth": "basic",
    }).encode()
    req = urllib.request.Request(
        SEARCH_URL, data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {settings.TAVILY_API_KEY}"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read()).get("results", [])


def _domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _fetch(doc_type: str) -> list[dict]:
    """Search each topic on the approved websites (blocking - run in a thread)."""
    label = PLAYBOOKS[doc_type]["label"]
    allowed = domains_for(doc_type)

    def one(topic: str) -> list[dict]:
        try:
            results = _http_search(f"{topic} - {label} standard contract clause", allowed)
        except Exception as e:
            logger.warning(f"Reference search failed for '{topic}': {e}")
            return []
        out = []
        for r in results:
            d = _domain(r.get("url", ""))
            if not any(d == a or d.endswith("." + a) for a in allowed):
                continue  # safety net: ignore anything outside the approved list
            snippet = " ".join((r.get("content") or "").split())[:350]
            if snippet:
                out.append({"topic": topic, "title": (r.get("title") or d)[:120], "url": r["url"], "domain": d, "snippet": snippet})
        return out

    with ThreadPoolExecutor(max_workers=6) as pool:
        groups = list(pool.map(one, _topics(doc_type)))
    refs, seen = [], set()
    for ref in (r for g in groups for r in g):
        if (ref["url"], ref["topic"]) in seen:
            continue
        seen.add((ref["url"], ref["topic"]))
        ref["id"] = f"S{len(refs) + 1}"
        refs.append(ref)
    return refs


def _fresh(fetched_at: datetime) -> bool:
    return (datetime.now(timezone.utc) - fetched_at).days < REFRESH_DAYS


async def get_references(doc_type: str) -> list[dict]:
    """Reference material for this document type from the approved websites ([] if unavailable)."""
    if not settings.TAVILY_API_KEY or doc_type not in PLAYBOOKS:
        return []
    key = _cache_key(doc_type)
    stale = None

    if key in _memory and _fresh(_memory[key][0]):
        return _memory[key][1]
    if Database.connected:
        try:
            row = await Database.cache_get(key)
            if row:
                fetched = datetime.fromisoformat(row[0])
                refs = json.loads(row[1])
                if _fresh(fetched):
                    _memory[key] = (fetched, refs)
                    STATUS["loaded"][doc_type] = len(refs)
                    return refs
                stale = refs
        except Exception as e:
            logger.warning(f"Reading saved references failed: {e}")

    refs = await asyncio.to_thread(_fetch, doc_type)
    if not refs:
        STATUS["message"] = "searches returned nothing - check TAVILY_API_KEY and the approved list"
        return stale or []
    now = datetime.now(timezone.utc)
    _memory[key] = (now, refs)
    STATUS["loaded"][doc_type] = len(refs)
    STATUS["message"] = "ready"
    if Database.connected:
        try:
            await Database.cache_set(key, now.isoformat(), json.dumps(refs))
        except Exception as e:
            logger.warning(f"Saving references failed: {e}")
    return refs


async def prefetch_all():
    """Warm the saved results for every document type (does nothing if they are still fresh)."""
    if not settings.TAVILY_API_KEY:
        return
    for doc_type in PLAYBOOKS:
        try:
            await get_references(doc_type)
        except Exception as e:
            logger.warning(f"Prefetch failed for {doc_type}: {e}")
