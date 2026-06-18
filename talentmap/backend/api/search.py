import asyncio
import logging
import re
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from models.base import async_session
from models.database import Author as AuthorModel, Paper as PaperModel, AuthorPaper, Institution
from services.search_service import fulltext_search, candidate_vector_search, fulltext_candidate_search, _has_chinese
from services.s2_client import search_papers as s2_search
from services.embedding_service import embed_text_cached
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/search", tags=["search"])

_s2_semaphore = asyncio.Semaphore(settings.external_api_qps)

_EMAIL_OK = ("available", "inferred", "found")


def _build_email_where(email_filter: str) -> str:
    if email_filter == "any":
        return " AND a.email IS NOT NULL AND a.email != ''"
    if email_filter == "verified":
        return " AND a.email_verified = TRUE AND a.email IS NOT NULL AND a.email != ''"
    return ""


async def _s2_search_with_limit(query: str, limit: int, retries: int = settings.external_api_retry):
    for attempt in range(retries):
        async with _s2_semaphore:
            try:
                return await s2_search(query, limit=limit)
            except Exception as e:
                if attempt == retries - 1:
                    raise
                await asyncio.sleep(1 * (attempt + 1))


class SearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    min_papers: int = Field(default=1, ge=0)
    sort_by: str = Field(default="relevance")
    email_filter: str = Field(default="all")
    category: Optional[str] = None
    sub_category: Optional[str] = None
    company: Optional[str] = None
    use_candidate_vectors: bool = False
    search_mode: str = Field(default="vector")


@router.post("")
async def search(req: SearchRequest):
    results, total, mode, cache_hit, dedup_count = await _do_search(req)
    return {"total": total, "results": results, "search_mode": mode, "_cache_hit": cache_hit, "dedup_count": dedup_count}


def _build_author_dict(author, affiliation: str, recent_papers: list) -> dict:
    email = author.email or ""
    inferred_company = getattr(author, 'inferred_company', "") or ""
    return {
        "id": str(author.id),
        "name": author.name,
        "affiliation": affiliation,
        "email": email,
        "topics": author.keywords or [],
        "paper_count": author.paper_count,
        "citation_count": author.citation_count,
        "h_index": author.h_index,
        "has_email": bool(email) and author.email_status in _EMAIL_OK,
        "email_status": author.email_status,
        "email_verified": bool(getattr(author, 'email_verified', False)) and bool(email),
        "inferred_company": inferred_company,
        "llm_verified": getattr(author, 'llm_verified', None),
        "llm_score": getattr(author, 'llm_score', None),
        "llm_evaluation": getattr(author, 'llm_evaluation', "") or "",
        "llm_match_reason": getattr(author, 'llm_match_reason', "") or "",
        "skill_tags": getattr(author, 'skill_tags', None) or {},
        "recent_papers": recent_papers,
        "coauthors": [],
    }


async def _enrich_author(session, author) -> dict:
    papers_sql = (
        select(PaperModel)
        .join(AuthorPaper)
        .where(AuthorPaper.author_id == author.id)
        .order_by(PaperModel.year.desc())
    )
    papers_result = await session.execute(papers_sql)
    recent_papers = [
        {"title": p.title, "year": p.year, "venue": p.venue, "url": p.url or "",
         "citation_count": p.citation_count or 0, "abstract": (p.abstract or "")[:200] if p.abstract else ""}
        for (p,) in papers_result.all()
    ]
    affiliation = ""
    if author.institution_id:
        inst_result = await session.execute(
            select(Institution).where(Institution.id == author.institution_id)
        )
        inst = inst_result.scalar_one_or_none()
        if inst:
            affiliation = inst.name
    return _build_author_dict(author, affiliation, recent_papers)


async def _search_by_category(session, category: str, sub_category: Optional[str], email_filter: str, page: int, page_size: int, company: Optional[str] = None) -> tuple[list[dict], int]:
    if sub_category:
        condition = "ac.sub_category = :sub"
        params = {"sub": sub_category}
    else:
        condition = "tc.category = :cat"
        params = {"cat": category}

    email_where = _build_email_where(email_filter)

    sql_params = {**params}
    company_where = ""
    if company:
        company_where = " AND (a.inferred_company ILIKE :co)"
        sql_params["co"] = f"%{company}%"

    count_result = await session.execute(text(f"""
        SELECT COUNT(DISTINCT a.id)
        FROM author_categories ac
        JOIN talent_categories tc ON tc.sub_category = ac.sub_category
        JOIN authors a ON a.id = ac.author_id
        WHERE {condition}{email_where}{company_where}
    """), sql_params)
    total = count_result.scalar() or 0

    rows = (await session.execute(text(f"""
        SELECT DISTINCT a.id, a.name, a.keywords, a.paper_count, a.citation_count,
                        a.h_index, a.email, a.email_status, a.email_verified,
                        a.llm_verified, a.llm_score, a.llm_evaluation, a.llm_match_reason, a.skill_tags,
                        a.inferred_company, ins.name as affiliation
        FROM author_categories ac
        JOIN talent_categories tc ON tc.sub_category = ac.sub_category
        JOIN authors a ON a.id = ac.author_id
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE {condition}{email_where}{company_where}
        ORDER BY a.citation_count DESC
        LIMIT :lim OFFSET :off
    """), {**sql_params, "lim": page_size, "off": (page - 1) * page_size})).all()

    results = []
    for row in rows:
        papers_sql = (
            select(PaperModel)
            .join(AuthorPaper)
            .where(AuthorPaper.author_id == row.id)
            .order_by(PaperModel.year.desc())
        )
        papers_result = await session.execute(papers_sql)
        recent_papers = [
            {"title": p.title, "year": p.year, "venue": p.venue, "url": p.url or "",
             "citation_count": p.citation_count or 0, "abstract": (p.abstract or "")[:200] if p.abstract else ""}
            for (p,) in papers_result.all()
        ]
        email = row.email or ""
        results.append({
            "id": str(row.id),
            "name": row.name,
            "affiliation": row.affiliation or "",
            "email": email,
            "topics": row.keywords or [],
            "paper_count": row.paper_count or 0,
            "citation_count": row.citation_count or 0,
            "h_index": row.h_index,
            "has_email": bool(email) and (row.email_status or "missing") in _EMAIL_OK,
            "email_status": row.email_status or "missing",
            "email_verified": bool(getattr(row, 'email_verified', False)) and bool(email),
            "inferred_company": row.inferred_company or "",
            "llm_verified": getattr(row, 'llm_verified', None),
            "llm_score": getattr(row, 'llm_score', None),
            "llm_evaluation": getattr(row, 'llm_evaluation', "") or "",
            "llm_match_reason": getattr(row, 'llm_match_reason', "") or "",
            "skill_tags": getattr(row, 'skill_tags', None) or {},
            "recent_papers": recent_papers,
            "coauthors": [],
        })
    return results, total


async def _filter_by_category(session, author_ids: list[str], category: Optional[str], sub_category: Optional[str]) -> set[str]:
    if not category and not sub_category:
        return set(author_ids)

    if sub_category:
        condition = "ac.sub_category = :sub"
        params = {"sub": sub_category}
    else:
        condition = "tc.category = :cat"
        params = {"cat": category}

    rows = (await session.execute(text(f"""
        SELECT DISTINCT ac.author_id
        FROM author_categories ac
        JOIN talent_categories tc ON tc.sub_category = ac.sub_category
        WHERE ac.author_id = ANY(:ids) AND {condition}
    """), {**params, "ids": author_ids})).all()

    return {str(row[0]) for row in rows}


async def _filter_results(results: list[dict], req: SearchRequest, session) -> list[dict]:
    if req.category or req.sub_category:
        ids = [r["id"] for r in results]
        keep = await _filter_by_category(session, ids, req.category, req.sub_category)
        results = [r for r in results if r["id"] in keep]
    if req.company:
        results = [r for r in results if req.company.lower() in r.get("inferred_company", "").lower()]
    return results


async def _do_search(req: SearchRequest):
    email_only = req.email_filter == "any" or req.email_filter == "verified"
    cache_hit = False
    async with async_session() as session:
        if not req.query.strip():
            if not req.category and not req.sub_category:
                if req.company:
                    count_sql = text("SELECT COUNT(*) FROM authors WHERE inferred_company ILIKE :co")
                    count_result = await session.execute(count_sql, {"co": f"%{req.company}%"})
                    total = count_result.scalar() or 0
                    rows = (await session.execute(text("""
                        SELECT id, name, keywords, paper_count, citation_count,
                               h_index, email, email_status, email_verified,
                               llm_verified, llm_score, llm_evaluation, llm_match_reason, skill_tags,
                               inferred_company
                        FROM authors
                        WHERE inferred_company ILIKE :co
                        ORDER BY citation_count DESC
                        LIMIT :lim OFFSET :off
                    """), {"co": f"%{req.company}%", "lim": req.page_size, "off": (req.page - 1) * req.page_size})).all()
                    ids = [str(row[0]) for row in rows]
                    papers_map = {}
                    if ids:
                        p_rows = (await session.execute(text("""
                            SELECT ap.author_id, p.title, p.year, p.venue, p.url
                            FROM author_papers ap
                            JOIN papers p ON p.id = ap.paper_id
                            WHERE ap.author_id = ANY(:ids)
                            ORDER BY p.year DESC
                        """), {"ids": ids})).all()
                        for row in p_rows:
                            aid = str(row[0])
                            if aid not in papers_map:
                                papers_map[aid] = []
                            papers_map[aid].append({"title": row[1], "year": row[2], "venue": row[3], "url": row[4] or ""})
                    results = []
                    for row in rows:
                        rid = str(row[0])
                        email = row.email or ""
                        results.append({
                            "id": rid, "name": row.name, "affiliation": "",
                            "email": email, "topics": row.keywords or [],
                            "paper_count": row.paper_count or 0, "citation_count": row.citation_count or 0,
                            "h_index": row.h_index,
                            "has_email": bool(email) and (row.email_status or "missing") in _EMAIL_OK,
                            "email_status": row.email_status or "missing",
                            "email_verified": bool(getattr(row, 'email_verified', False)) and bool(email),
                            "inferred_company": row.inferred_company or "",
                            "llm_verified": getattr(row, 'llm_verified', None),
                            "llm_score": getattr(row, 'llm_score', None),
                            "llm_evaluation": getattr(row, 'llm_evaluation', "") or "",
                            "llm_match_reason": getattr(row, 'llm_match_reason', "") or "",
                            "skill_tags": getattr(row, 'skill_tags', None) or {},
                            "recent_papers": papers_map.get(rid, [])[:3], "coauthors": [],
                        })
                    return results, total, "company", False, 0
                return [], 0, "none", False, 0
            return results, total, "category", False, 0

        # ── Path A: 全文关键词搜索（直接搜 candidate_embeddings.summary_tsv）──
        if req.search_mode == "fulltext":
            ft_results, ft_total = await fulltext_candidate_search(
                session, req.query, source_type="papers",
                limit=req.page_size, email_only=email_only,
                offset=(req.page - 1) * req.page_size,
            )
            if ft_results:
                ft_results = await _filter_results(ft_results, req, session)
                return ft_results[:req.page_size], ft_total, "fulltext_candidate", False, 0
            return [], 0, "fulltext_candidate", False, 0

        # ── Path B: 语义向量搜索（本地 tab）──
        if req.use_candidate_vectors and req.query.strip():
            try:
                query_embedding, cache_hit = await embed_text_cached(req.query)
                sim_threshold = 0.3 if _has_chinese(req.query) else 0.45
                vec_results, vec_total = await candidate_vector_search(
                    session, query_embedding, source_type="papers",
                    limit=req.page_size, email_only=email_only,
                    offset=(req.page - 1) * req.page_size,
                    similarity_threshold=sim_threshold,
                )
                if vec_results:
                    if req.company:
                        vec_results = [r for r in vec_results if req.company.lower() in r.get("inferred_company", "").lower()]
                        vec_total = len(vec_results)
                    return vec_results, vec_total, "candidate_vector", cache_hit, 0
            except Exception as e:
                logger.warning(f"Vector search failed, fallback to fulltext: {e}")
            results = await fulltext_search(
                session, req.query, limit=req.page_size + 10,
                min_papers=req.min_papers, email_only=email_only,
            )
            if results:
                if req.category or req.sub_category:
                    ids = [r["id"] for r in results]
                    keep = await _filter_by_category(session, ids, req.category, req.sub_category)
                    results = [r for r in results if r["id"] in keep]
                if req.company:
                    results = [r for r in results if req.company.lower() in r.get("inferred_company", "").lower()]
                return results[:req.page_size], len(results), "fulltext", False, 0
            return [], 0, "none", False, 0

        # ── Path C: S2 实时搜索（学术 tab，先爬取再返回新人选）──
        if req.query.strip():
            try:
                s2_data = await _s2_search_with_limit(req.query, limit=min(50, req.page_size * 2))
                papers = s2_data.get("data", [])
                s2_results = []
                seen = set()
                new_s2_ids = set()
                dedup_count = 0
                from services.ingestion import ingest_paper, ingest_author
                for p in papers:
                    paper_obj = await ingest_paper(session, p)
                    if paper_obj:
                        for idx, auth in enumerate(p.get("authors", [])):
                            s2_id = auth.get("authorId")
                            if s2_id and s2_id not in seen:
                                _, is_new = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                                if is_new:
                                    new_s2_ids.add(s2_id)
                                else:
                                    dedup_count += 1
                                seen.add(s2_id)
                await session.commit()
                if new_s2_ids:
                    db_result = await session.execute(
                        select(AuthorModel).where(AuthorModel.s2_author_id.in_(list(new_s2_ids)))
                    )
                    db_authors = db_result.scalars().all()
                    for author in db_authors:
                        d = await _enrich_author(session, author)
                        if req.category or req.sub_category:
                            keep = await _filter_by_category(session, [d["id"]], req.category, req.sub_category)
                            if d["id"] not in keep:
                                continue
                        if req.company:
                            if req.company.lower() not in d.get("inferred_company", "").lower():
                                continue
                        s2_results.append(d)
                return s2_results[:req.page_size], len(s2_results), "s2_realtime", False, dedup_count
            except Exception:
                return [], 0, "none", False, 0
