import logging
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session
from services.embedding_service import embed_text_cached
from services.search_service import candidate_vector_search, _enrich_github_repos
from services.search_service import _enrich_github_repos

router = APIRouter(prefix="/api/github", tags=["github"])

logger = logging.getLogger(__name__)


class GithubSearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: str = Field(default="commit_count", pattern=r"^(commit_count|name)$")
    email_filter: str = Field(default="all")
    verify_filter: str = Field(default="all")
    has_contact: bool = Field(default=False)
    search_mode: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    sub_category: Optional[str] = None
    use_candidate_vectors: bool = False


def _build_where(req: GithubSearchRequest):
    clauses = []
    params = {}

    if req.query:
        clauses.append(
            "(email ILIKE :q OR name ILIKE :q OR github_username ILIKE :q"
            " OR company ILIKE :q OR bio ILIKE :q"
            " OR ARRAY_TO_STRING(repo_names, ' ') ILIKE :q"
            " OR skill_tags::text ILIKE :q)"
        )
        params["q"] = f"%{req.query}%"

    if req.search_mode is not None:
        clauses.append("search_mode = :sm")
        params["sm"] = req.search_mode

    if req.company is not None:
        clauses.append("(company ILIKE :co OR inferred_company ILIKE :co)")
        params["co"] = f"%{req.company}%"

    if req.location is not None:
        clauses.append("location ILIKE :loc")
        params["loc"] = f"%{req.location}%"

    if req.has_contact:
        clauses.append(
            "(email IS NOT NULL AND email != '' AND (blog IS NOT NULL AND blog != ''))"
        )

    if req.sub_category is not None:
        clauses.append("sub_category = :sc")
        params["sc"] = req.sub_category

    if req.email_filter == "any":
        clauses.append("email IS NOT NULL AND email != ''")
    elif req.email_filter == "verified":
        clauses.append("email IS NOT NULL AND email != '' AND llm_verified = TRUE")

    if req.verify_filter == "verified":
        clauses.append("llm_verified = TRUE")
    elif req.verify_filter == "unverified":
        clauses.append("llm_verified IS NULL")
    elif req.verify_filter == "rejected":
        clauses.append("llm_verified = FALSE")

    if not clauses:
        return "TRUE", {}

    return " AND ".join(clauses), params


@router.post("/search")
async def search_github(req: GithubSearchRequest):
    cache_hit = False
    if req.use_candidate_vectors and req.query.strip():
        try:
            query_embedding, cache_hit = await embed_text_cached(req.query)
            async with async_session() as session:
                vec_results, vec_total = await candidate_vector_search(
                    session, query_embedding, source_type="github",
                    limit=req.page_size, email_only=req.email_filter == "any" or req.email_filter == "verified",
                    offset=(req.page - 1) * req.page_size,
                )
                if vec_results:
                    return {"total": vec_total, "results": vec_results, "_cache_hit": cache_hit}
        except Exception:
            pass

    where_clause, params = _build_where(req)
    params["lim"] = req.page_size
    params["off"] = (req.page - 1) * req.page_size

    order_col = "commit_count" if req.sort_by == "commit_count" else "name"

    async with async_session() as session:
        count_sql = text(f"SELECT COUNT(*) FROM github_authors WHERE {where_clause}")
        count_result = await session.execute(count_sql, params)
        total = count_result.scalar() or 0

        select_sql = text(f"""
            SELECT id, email, name, github_id, github_username, github_url,
                   avatar_url, company, blog, location, bio,
                   search_query, search_mode, repo_names, repos, commit_count,
                   llm_verified, llm_evaluation, llm_match_reason,
                   sub_category, verified_at, inferred_company,
                   skill_tags, llm_score,
                   followers, public_repos, hireable, account_created_at, twitter_username
            FROM github_authors
            WHERE {where_clause}
            ORDER BY {order_col} DESC
            LIMIT :lim OFFSET :off
        """)
        rows = (await session.execute(select_sql, params)).all()

    results = []
    for r in rows:
        results.append({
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
            "skill_tags": r[22] if r[22] else {},
            "llm_score": r[23] if r[23] is not None else None,
            "followers": r[24] if r[24] is not None else 0,
            "public_repos": r[25] if r[25] is not None else 0,
            "hireable": r[26] if r[26] is not None else None,
            "account_created_at": r[27].isoformat() if r[27] else None,
            "twitter_username": r[28] or "",
        })

    async with async_session() as enrich_session:
        await _enrich_github_repos(enrich_session, results)

    return {"total": total, "results": results, "_cache_hit": cache_hit}
