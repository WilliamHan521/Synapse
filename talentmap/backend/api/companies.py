import logging
from typing import Optional
from fastapi import APIRouter, Query
from sqlalchemy import text
from models.base import async_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["companies"])


@router.get("/companies")
async def list_companies(search: Optional[str] = Query(default="", max_length=200)):
    async with async_session() as session:
        rows = await session.execute(text("""
            SELECT company_name, SUM(cnt) as total_count FROM (
                SELECT inferred_company as company_name, COUNT(*) as cnt
                FROM authors
                WHERE inferred_company IS NOT NULL AND inferred_company != ''
                GROUP BY inferred_company
                UNION ALL
                SELECT company, COUNT(*)
                FROM github_authors
                WHERE company IS NOT NULL AND company != ''
                GROUP BY company
                UNION ALL
                SELECT inferred_company, COUNT(*)
                FROM github_authors
                WHERE inferred_company IS NOT NULL AND inferred_company != ''
                GROUP BY inferred_company
            ) sub
            GROUP BY company_name
            ORDER BY total_count DESC
        """))
        all_companies = [{"name": row[0], "count": row[1]} for row in rows.all()]
    if search:
        q = search.lower()
        all_companies = [c for c in all_companies if q in c["name"].lower()]
    return {"companies": all_companies}


@router.get("/companies/{company}/people")
async def get_company_people(
    company: str,
    source: str = Query(default="all", pattern=r"^(all|papers|github)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    async with async_session() as session:
        papers_results = []
        papers_total = 0
        github_results = []
        github_total = 0

        if source in ("all", "papers"):
            count_sql = text("""
                SELECT COUNT(*) FROM authors
                WHERE inferred_company IS NOT NULL AND inferred_company != ''
                AND inferred_company ILIKE :co
            """)
            count_result = await session.execute(count_sql, {"co": f"%{company}%"})
            papers_total = count_result.scalar() or 0

            rows = (await session.execute(text("""
                SELECT id, name, keywords, paper_count, citation_count,
                       h_index, email, email_status, email_verified, inferred_company
                FROM authors
                WHERE inferred_company IS NOT NULL AND inferred_company != ''
                AND inferred_company ILIKE :co
                ORDER BY citation_count DESC
                LIMIT :lim OFFSET :off
            """), {"co": f"%{company}%", "lim": page_size, "off": (page - 1) * page_size})).all()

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

            for row in rows:
                rid = str(row[0])
                email = row.email or ""
                papers_results.append({
                    "id": rid,
                    "name": row.name,
                    "affiliation": "",
                    "email": email,
                    "topics": row.keywords or [],
                    "paper_count": row.paper_count or 0,
                    "citation_count": row.citation_count or 0,
                    "h_index": row.h_index,
                    "has_email": bool(email) and row.email_status in ("available", "inferred", "found"),
                    "email_status": row.email_status or "missing",
                    "email_verified": bool(getattr(row, 'email_verified', False)) and bool(email),
                    "inferred_company": row.inferred_company or "",
                    "recent_papers": papers_map.get(rid, [])[:3],
                    "coauthors": [],
                })

        if source in ("all", "github"):
            count_sql = text("""
                SELECT COUNT(*) FROM github_authors
                WHERE (company ILIKE :co OR inferred_company ILIKE :co)
            """)
            count_result = await session.execute(count_sql, {"co": f"%{company}%"})
            github_total = count_result.scalar() or 0

            rows = (await session.execute(text("""
                SELECT id, email, name, github_id, github_username, github_url,
                       avatar_url, company, blog, location, bio,
                       search_query, search_mode, repo_names, repos, commit_count,
                       llm_verified, llm_evaluation, llm_match_reason,
                       sub_category, verified_at, inferred_company
                FROM github_authors
                WHERE (company ILIKE :co OR inferred_company ILIKE :co)
                ORDER BY commit_count DESC
                LIMIT :lim OFFSET :off
            """), {"co": f"%{company}%", "lim": page_size, "off": (page - 1) * page_size})).all()

            for r in rows:
                github_results.append({
                    "id": str(r[0]),
                    "email": r[1] or "",
                    "name": r[2] or "",
                    "github_id": r[3],
                    "github_username": r[4] or "",
                    "github_url": r[5] or "",
                    "avatar_url": r[6] or "",
                    "company": r[7] or "",
                    "blog": r[8] or "",
                    "location": r[9] or "",
                    "bio": r[10] or "",
                    "search_query": r[11] or "",
                    "search_mode": r[12] or "",
                    "repo_names": r[13] or [],
                    "repos": r[14] if r[14] else {},
                    "commit_count": r[15] or 0,
                    "llm_verified": r[16] if r[16] is not None else None,
                    "llm_evaluation": r[17] or "",
                    "llm_match_reason": r[18] or "",
                    "sub_category": r[19] or "",
                    "verified_at": r[20].isoformat() if r[20] else None,
                    "inferred_company": r[21] or "",
                })

    return {
        "total": papers_total + github_total,
        "papers_total": papers_total,
        "github_total": github_total,
        "papers": papers_results,
        "github": github_results,
    }
