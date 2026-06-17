import asyncio
import logging
from typing import Optional
import httpx
from config import settings
from services.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

S2_BASE_URL = "https://api.semanticscholar.org/graph/v1"

_s2_rate_limiter = RateLimiter(calls=1, period=1)


def _build_headers() -> dict:
    headers = {}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key
    return headers


async def _s2_request(url: str, params: dict) -> httpx.Response:
    headers = _build_headers()
    for attempt in range(1 + settings.external_api_retry):
        await _s2_rate_limiter.acquire()
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url, params=params, headers=headers)
        if resp.status_code != 429:
            return resp
        retry_after = int(resp.headers.get("Retry-After", 5 * (3 ** attempt)))
        logger.warning(f"S2 rate limited (429), retrying in {retry_after}s (attempt {attempt + 1}/{settings.external_api_retry})")
        await asyncio.sleep(retry_after)
    return resp


async def search_papers(
    query: str,
    limit: int = 10,
    year_from: int = 2023,
    year_to: Optional[int] = None,
    offset: int = 0,
    fields_of_study: Optional[str] = None,
    open_access_pdf: Optional[bool] = None,
    publication_types: Optional[str] = None,
) -> dict:
    url = f"{S2_BASE_URL}/paper/search"
    year_str = f"{year_from}-{year_to}" if year_to else f"{year_from}-"
    params = {
        "query": query,
        "limit": limit,
        "offset": offset,
        "year": year_str,
        "fields": "paperId,title,abstract,year,authors.authorId,authors.name,authors.affiliations,externalIds,citationCount,venue,fieldsOfStudy,publicationTypes,openAccessPdf,tldr"
    }
    if fields_of_study:
        params["fieldsOfStudy"] = fields_of_study
    if open_access_pdf is not None:
        params["openAccessPdf"] = "true" if open_access_pdf else "false"
    if publication_types:
        params["publicationTypes"] = publication_types
    resp = await _s2_request(url, params)
    resp.raise_for_status()
    return resp.json()


async def get_author(author_id: str) -> Optional[dict]:
    url = f"{S2_BASE_URL}/author/{author_id}"
    params = {"fields": "authorId,name,paperCount,citationCount,hIndex,affiliations,homepage"}
    resp = await _s2_request(url, params)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def get_paper_details(paper_id: str) -> Optional[dict]:
    url = f"{S2_BASE_URL}/paper/{paper_id}"
    params = {"fields": "paperId,title,abstract,year,authors,citations,externalIds,citationCount,venue,embedding"}
    resp = await _s2_request(url, params)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()
