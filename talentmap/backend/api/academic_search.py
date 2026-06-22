import uuid
import re
import logging
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import text, select
from models.base import async_session
from models.database import Author as AuthorModel, Paper as PaperModel, AuthorPaper
from services.s2_client import search_papers as s2_search
from services.arxiv_client import fetch_pdf_first_page_text
from services.email_extractor import extract_confirmed_email, extract_all_emails
from services.author_filter import has_chinese_author
from services.ingestion import ingest_paper, ingest_author
from services.backfill_service import normalize_cjk_latin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/academic-search", tags=["academic-search"])


class AcademicSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    max_papers: int = Field(default=50, ge=1, le=100)
    year_from: int = Field(default=2020, ge=2010)
    year_to: Optional[int] = None
    offset: int = Field(default=0, ge=0)
    fields_of_study: Optional[str] = None
    filter_chinese: bool = False


def _email_matches_name(email: str, author_name: str) -> bool:
    local_clean = re.sub(r'[._\-\d]', '', email.split("@")[0].lower())
    return any(part in local_clean for part in author_name.strip().lower().split())


def _get_email_for_author(author_name: str, confirmed_email: Optional[str], all_emails: list[str]) -> Optional[str]:
    if confirmed_email and _email_matches_name(confirmed_email, author_name):
        return confirmed_email
    for e in all_emails:
        if confirmed_email and e == confirmed_email:
            continue
        if _email_matches_name(e, author_name):
            return e
    return None


def _build_summary_text(name: str, author, papers: list) -> str:
    parts = [
        f"Name: {name}",
        f"Affiliations: {author.affiliations or []}",
        f"h-index: {author.h_index or 0} | Citations: {author.citation_count or 0} | Papers: {author.paper_count or 0}",
        f"Topics: {author.keywords or []}",
    ]
    for p in papers[:5]:
        title = (p.title or "")[:200]
        venue = (p.venue or "")[:80]
        abstract = (p.abstract or "")[:300]
        parts.append(f"Paper: \"{title}\" — {venue} ({p.year or ''}), cites: {p.citation_count or 0}")
        if abstract:
            parts.append(f"Abstract: {abstract}")
    return normalize_cjk_latin("\n".join(parts))[:8000]


def _build_result(author, papers: list) -> dict:
    email = author.email or ""
    recent = []
    for p in papers[:3]:
        recent.append({
            "title": p.title or "",
            "year": p.year or "",
            "venue": p.venue or "",
            "url": p.url or "",
            "citation_count": p.citation_count or 0,
            "abstract": (p.abstract or "")[:200] if p.abstract else "",
        })
    return {
        "id": str(author.id),
        "name": author.name or "",
        "affiliation": "",
        "email": email,
        "topics": [],
        "paper_count": author.paper_count or 0,
        "citation_count": author.citation_count or 0,
        "h_index": author.h_index,
        "has_email": bool(email),
        "email_status": author.email_status or "missing",
        "email_verified": bool(getattr(author, 'email_verified', False)) and bool(email),
        "inferred_company": "",
        "llm_verified": getattr(author, 'llm_verified', None),
        "llm_score": getattr(author, 'llm_score', None),
        "llm_evaluation": getattr(author, 'llm_evaluation', "") or "",
        "llm_match_reason": getattr(author, 'llm_match_reason', "") or "",
        "skill_tags": getattr(author, 'skill_tags', None) or {},
        "recent_papers": recent,
        "coauthors": [],
    }


@router.post("")
async def academic_search(req: AcademicSearchRequest):
    logger.info(f"Academic search: query={req.query}, max_papers={req.max_papers}")
    try:
        async with async_session() as session:
            # ── 预加载 DB 中已有的 s2_id 和 email ──
            existing_email_rows = (await session.execute(
                text("SELECT DISTINCT LOWER(email) FROM authors WHERE email IS NOT NULL AND email != ''")
            )).all()
            existing_emails = {row[0] for row in existing_email_rows}
            existing_s2_rows = (await session.execute(
                text("SELECT s2_author_id FROM authors WHERE s2_author_id IS NOT NULL")
            )).all()
            existing_s2_ids = {row[0] for row in existing_s2_rows}

            logger.info(f"Pre-loaded: {len(existing_emails)} emails, {len(existing_s2_ids)} s2_ids in DB")

            # ── 1. S2 API 爬取论文 ──
            s2_data = await s2_search(
                req.query, limit=req.max_papers, year_from=req.year_from,
                year_to=req.year_to, offset=req.offset,
                fields_of_study=req.fields_of_study,
            )
            papers = s2_data.get("data", [])

            seen_s2_ids = set()
            results = []
            dedup_count = 0

            for p in papers:
                authors_data = p.get("authors", [])
                if req.filter_chinese and not has_chinese_author(authors_data):
                    logger.info(f"  Filtered (no Chinese author): {p.get('title', '')[:60]}")
                    continue

                # ── 2a. 入库论文 ──
                paper_obj = await ingest_paper(session, p, skip_embedding=True)
                if not paper_obj:
                    continue

                # ── 2b. 下载 PDF 提取邮箱 ──
                arxiv_id = p.get("externalIds", {}).get("ArXiv")
                pdf_text = None
                if arxiv_id:
                    try:
                        pdf_text = await fetch_pdf_first_page_text(arxiv_id)
                    except Exception as e:
                        logger.warning(f"  PDF fetch failed for {arxiv_id}: {e}")
                confirmed_email = extract_confirmed_email(pdf_text) if pdf_text else None
                all_emails = extract_all_emails(pdf_text) if pdf_text else []

                # ── 2c. 遍历作者 ──
                for idx, auth in enumerate(authors_data):
                    s2_id = auth.get("authorId")
                    if not s2_id or s2_id in seen_s2_ids:
                        continue
                    seen_s2_ids.add(s2_id)

                    # 已有 s2_id → dedup
                    if s2_id in existing_s2_ids:
                        dedup_count += 1
                        continue

                    # 尝试取邮箱
                    email = auth.get("email") or ""
                    if not email and pdf_text:
                        matched = _get_email_for_author(auth.get("name", ""), confirmed_email, all_emails)
                        if matched:
                            email = matched

                    if not email:
                        continue

                    # 邮箱已存在 → dedup
                    if email.lower() in existing_emails:
                        dedup_count += 1
                        continue

                    # ── 新人选 → 入库 + 加入结果 ──
                    try:
                        author_obj, _ = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                    except Exception as e:
                        logger.warning(f"  ingest_author failed for {auth.get('name', '')}: {e}")
                        continue
                    if not author_obj:
                        continue

                    # 设置邮箱
                    author_obj.email = email
                    author_obj.email_status = "found"
                    author_obj.email_source = "arxiv_pdf"

                    # 写入 candidate_embeddings（只写 text，不做向量）
                    papers_for_author = (await session.execute(
                        select(PaperModel).join(AuthorPaper).where(AuthorPaper.author_id == author_obj.id)
                        .order_by(PaperModel.citation_count.desc()).limit(5)
                    )).scalars().all()
                    summary = _build_summary_text(auth.get("name", ""), author_obj, papers_for_author)
                    ce_id = str(uuid.uuid4())
                    await session.execute(
                        text(f"""
                            INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text, embedding)
                            VALUES ('{ce_id}', 'papers', :sid, :email, :name, :summary, NULL)
                            ON CONFLICT (source_type, source_id) DO UPDATE
                            SET email = EXCLUDED.email,
                                name = EXCLUDED.name,
                                summary_text = EXCLUDED.summary_text,
                                updated_at = NOW()
                        """),
                        {"sid": str(author_obj.id), "email": email, "name": auth.get("name", ""), "summary": summary},
                    )

                    # 收集该 author 的这篇论文
                    results.append(_build_result(author_obj, [paper_obj]))
                    existing_emails.add(email.lower())
                    existing_s2_ids.add(s2_id)

                    logger.info(f"  NEW: {auth.get('name', '')} <{email}> paper: {paper_obj.title[:60] if paper_obj.title else ''}")

                # 每篇论文处理完 flush 一下，让 ORM 把 AuthorPaper 等写下去
                try:
                    await session.flush()
                except Exception:
                    await session.rollback()
                    continue

            await session.commit()
            logger.info(f"Academic search done: {len(results)} new, {dedup_count} deduped")
            return {"total": len(results), "results": results, "dedup_count": dedup_count}

    except Exception as e:
        logger.error(f"Academic search failed: {e}", exc_info=True)
        return {"total": 0, "results": [], "dedup_count": 0}
