import uuid
import asyncio
import logging
import re
import httpx
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional
from sqlalchemy import text
from models.base import async_session, engine
from services.s2_client import search_papers as s2_search, get_paper_details
from services.arxiv_client import search_arxiv, fetch_pdf_first_page_text
from services.email_extractor import extract_confirmed_email, extract_all_emails
from services.ingestion import ingest_paper, ingest_author
from services.embedding_service import embed_text
from services.author_filter import has_chinese_author
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

_pdf_text_cache: dict[str, str] = {}

router = APIRouter(prefix="/api/crawl", tags=["crawl"])


class CrawlRequest(BaseModel):
    source: str = Field(..., pattern="^(s2|arxiv)$")
    query: str = Field(..., min_length=2)
    max_papers: int = Field(default=500, ge=1, le=1000)
    year_from: int = Field(default=2023, ge=2010)
    year_to: int = Field(default=2026, ge=2010)
    offset: int = Field(default=0, ge=0)
    fields_of_study: Optional[str] = None
    open_access_pdf: Optional[bool] = None
    publication_types: Optional[str] = None
    skip_embedding: bool = True
    filter_chinese: bool = False
    auto_embedding: bool = False
    sub_category: Optional[str] = None


@router.post("")
async def trigger_crawl(req: CrawlRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_crawl_task,
        req.source, req.query, req.max_papers, req.year_from, req.year_to,
        req.skip_embedding, req.filter_chinese, req.auto_embedding,
        req.offset, req.fields_of_study, req.open_access_pdf, req.publication_types,
        req.sub_category,
    )
    return {
        "status": "running",
        "message": f"Crawl task started — fetching from {req.source} for query '{req.query}'",
        "estimated_seconds": 30
    }


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
async def _process_crawl_task(
    source: str, query: str, max_papers: int, year_from: int, year_to: int,
    skip_embedding: bool = True, filter_chinese: bool = False,
    auto_embedding: bool = False,
    offset: int = 0, fields_of_study: Optional[str] = None,
    open_access_pdf: Optional[bool] = None, publication_types: Optional[str] = None,
    sub_category: Optional[str] = None,
):
    logger.info(f"Starting crawl task: source={source}, query={query}, max_papers={max_papers}")
    try:
        if source == "s2":
            s2_data = await s2_search(
                query, limit=max_papers, year_from=year_from, year_to=year_to,
                offset=offset, fields_of_study=fields_of_study,
                open_access_pdf=open_access_pdf, publication_types=publication_types,
            )
            papers = s2_data.get("data", [])
        else:
            arxiv_data = await search_arxiv(query, max_results=min(max_papers, 100))
            papers = arxiv_data

        if filter_chinese:
            authors_key = "authors" if source == "s2" else "authors"
            before = len(papers)
            papers = [p for p in papers if has_chinese_author(p.get(authors_key, []))]
            logger.info(f"Chinese filter: {before} -> {len(papers)} papers ({before - len(papers)} filtered out)")

        async with async_session() as session:
            for paper in papers:
                try:
                    if source == "s2":
                        paper_obj = await ingest_paper(session, paper, skip_embedding=skip_embedding)
                        if paper_obj:
                            author_objs = []
                            authors_data = paper.get("authors", [])
                            for idx, auth in enumerate(authors_data):
                                author, _ = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                                if author:
                                    author_objs.append((idx, author, auth.get("name", "")))
                            pdf_text = None
                            if paper_obj.arxiv_id:
                                pdf_text = await _get_pdf_text_cached(paper_obj.arxiv_id)
                            else:
                                pdf_url = paper.get("openAccessPdf", {})
                                if isinstance(pdf_url, dict) and pdf_url.get("url"):
                                    pdf_text = await _fetch_pdf_text_from_url(pdf_url["url"])
                            if pdf_text:
                                await _assign_paper_emails(session, paper_obj.id, author_objs, pdf_text)
                        if paper_obj:
                            await _save_paper_categories(session, paper_obj.id, sub_category)
                        await session.commit()
                    else:
                        arxiv_id = paper.get("arxiv_id", "")
                        if arxiv_id:
                            s2_detail = await _search_s2_by_arxiv(arxiv_id)
                            if s2_detail:
                                paper_obj = await ingest_paper(session, s2_detail, skip_embedding=skip_embedding)
                                if paper_obj:
                                    author_objs = []
                                    authors_data = s2_detail.get("authors", [])
                                    for idx, auth in enumerate(authors_data):
                                        author = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                                        if author:
                                            author_objs.append((idx, author, auth.get("name", "")))
                                    pdf_text = await _get_pdf_text_cached(arxiv_id)
                                    if pdf_text:
                                        await _assign_paper_emails(session, paper_obj.id, author_objs, pdf_text)
                                await session.commit()
                                if paper_obj:
                                    await _save_paper_categories(session, paper_obj.id, sub_category)
                except Exception as paper_err:
                    logger.error(f"Error processing paper {paper.get('title', 'unknown')}: {paper_err}")
                    await session.rollback()
                    continue
        logger.info(f"Crawl task completed: processed {len(papers)} papers from {source}")

        if auto_embedding:
            logger.info("Auto-embedding triggered, generating embeddings for papers without embeddings...")
            from services.embedding_service import embed_batch
            async with engine.begin() as conn:
                result = await conn.execute(
                    text("SELECT id, title, abstract FROM papers WHERE embedding IS NULL")
                )
                rows = result.all()
            if not rows:
                logger.info("All papers already have embeddings.")
                return
            for i in range(0, len(rows), 10):
                batch = rows[i:i + 10]
                texts = []
                ids = []
                for r in batch:
                    t = f"{r.title or ''} {r.abstract or ''}"[:8000]
                    if t.strip():
                        texts.append(t)
                        ids.append(r.id)
                if not texts:
                    continue
                vecs = await embed_batch(texts)
                async with engine.begin() as conn:
                    for pid, vec in zip(ids, vecs):
                        vs = "[" + ",".join(str(v) for v in vec) + "]"
                        await conn.execute(
                            text(f"UPDATE papers SET embedding = '{vs}'::vector WHERE id = :id"),
                            {"id": pid},
                        )
                logger.info(f"Embedding: {min(i + 10, len(rows))}/{len(rows)} done")
            logger.info("Auto-embedding completed.")
    except Exception as e:
        logger.error(f"Crawl task failed: {e}")
        raise


async def _search_s2_by_arxiv(arxiv_id: str) -> Optional[dict]:
    try:
        result = await s2_search(arxiv_id, limit=1)
        if result and result.get("data"):
            paper_id = result["data"][0]["paperId"]
            return await get_paper_details(paper_id)
    except Exception:
        pass
    return None


async def _get_pdf_text_cached(arxiv_id: str) -> Optional[str]:
    if arxiv_id in _pdf_text_cache:
        return _pdf_text_cache[arxiv_id]
    try:
        text = await fetch_pdf_first_page_text(arxiv_id)
        _pdf_text_cache[arxiv_id] = text
        return text
    except Exception as e:
        logger.warning(f"PDF fetch/extract failed for {arxiv_id}: {e}")
        return None


async def _fetch_pdf_text_from_url(url: str) -> Optional[str]:
    if url in _pdf_text_cache:
        return _pdf_text_cache[url]
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url, follow_redirects=True)
            resp.raise_for_status()
        import fitz
        doc = fitz.open(stream=resp.content, filetype="pdf")
        text = ""
        for page in doc:
            text += page.get_text()
            if len(text) > 2000:
                break
        doc.close()
        if text.strip():
            _pdf_text_cache[url] = text
            return text
    except Exception as e:
        logger.warning(f"PDF fetch/extract failed for URL {url}: {e}")
    return None


async def _save_paper_categories(session, paper_id: uuid.UUID, sub_category: Optional[str]):
    if not sub_category:
        return
    for cat in _parse_categories(sub_category):
        await session.execute(
            text("INSERT INTO paper_categories (paper_id, sub_category) VALUES (:pid, :cat) ON CONFLICT DO NOTHING"),
            {"pid": paper_id, "cat": cat},
        )
        await session.execute(
            text("""
                INSERT INTO author_categories (author_id, sub_category)
                SELECT ap.author_id, :cat FROM author_papers ap WHERE ap.paper_id = :pid
                ON CONFLICT DO NOTHING
            """),
            {"pid": paper_id, "cat": cat},
        )
    await session.commit()


def _parse_categories(sub_category: str) -> list[str]:
    return [c.strip() for c in sub_category.split(",") if c.strip()]


def _email_matches_name(email: str, author_name: str) -> bool:
    local_clean = re.sub(r'[._\-\d]', '', email.split("@")[0].lower())
    return any(part in local_clean for part in author_name.strip().lower().split())


async def _set_author_email_authorpaper(session, author, paper_id, email, verified=False):
    if not author.email:
        author.email = email
        author.email_status = "found"
        author.email_source = "arxiv_pdf"
        author.email_verified = verified
    await session.execute(
        text("UPDATE author_papers SET author_email = :email WHERE author_id = :aid AND paper_id = :pid AND (author_email IS NULL OR author_email = '')"),
        {"email": email, "aid": author.id, "pid": paper_id},
    )


async def _assign_paper_emails(session, paper_id, author_objs, pdf_text):
    email_c = extract_confirmed_email(pdf_text)
    all_emails = extract_all_emails(pdf_text)

    seen = set()
    if email_c:
        seen.add(email_c)
        await _assign_single_email(session, paper_id, author_objs, email_c, verified=True)

    for email in all_emails:
        if email in seen:
            continue
        seen.add(email)
        await _assign_single_email(session, paper_id, author_objs, email, verified=False)


async def _assign_single_email(session, paper_id, author_objs, email, verified):
    assigned = False
    for idx, author_obj, author_name in author_objs:
        if _email_matches_name(email, author_name):
            await _set_author_email_authorpaper(session, author_obj, paper_id, email, verified=verified)
            assigned = True
            break

    if not assigned:
        for idx, author_obj, author_name in author_objs:
            if not author_obj.email:
                await _set_author_email_authorpaper(session, author_obj, paper_id, email, verified=False)
                assigned = True
                break

    if not assigned:
        _, last_author, _ = author_objs[-1]
        await session.execute(
            text("UPDATE author_papers SET author_email = :email WHERE author_id = :aid AND paper_id = :pid AND (author_email IS NULL OR author_email = '')"),
            {"email": email, "aid": last_author.id, "pid": paper_id},
        )
