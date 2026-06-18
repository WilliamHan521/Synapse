import re
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def _enrich_github_repos(session: AsyncSession, results: list[dict]):
    """批量查询 own_repos / contrib_repos 并注入搜索结果"""
    ids = [r["id"] for r in results]
    if not ids:
        return

    own_map: dict[str, list] = {}
    contrib_map: dict[str, list] = {}

    own_rows = (await session.execute(text("""
        SELECT gar.author_id, gr.repo_full_name, gr.name, gr.owner,
               gr.description, gr.language, gr.topics, gr.stars, gr.html_url,
               gar.recent_commits, gar.commit_count
        FROM github_author_repos gar
        JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
        WHERE gar.author_id = ANY(:ids) AND gar.is_own = TRUE
        ORDER BY gr.stars DESC
    """), {"ids": ids})).all()
    for r in own_rows:
        aid = str(r[0])
        own_map.setdefault(aid, []).append({
            "repo_full_name": r[1], "description": r[4] or "",
            "language": r[5], "topics": r[6] or [],
            "stars": r[7] or 0,
            "html_url": r[8] or "",
            "recent_commits": r[9] or [],
            "commit_count": r[10] or 0,
        })

    contrib_rows = (await session.execute(text("""
        SELECT gar.author_id, gr.repo_full_name, gr.name, gr.owner,
               gr.description, gr.language, gr.topics, gr.stars, gr.html_url,
               gar.recent_commits, gar.commit_count
        FROM github_author_repos gar
        JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
        WHERE gar.author_id = ANY(:ids) AND gar.is_own = FALSE
        ORDER BY gr.stars DESC
    """), {"ids": ids})).all()
    for r in contrib_rows:
        aid = str(r[0])
        contrib_map.setdefault(aid, []).append({
            "repo_full_name": r[1], "description": r[4] or "",
            "language": r[5], "topics": r[6] or [],
            "stars": r[7] or 0,
            "html_url": r[8] or "",
            "recent_commits": r[9] or [],
            "commit_count": r[10] or 0,
        })

    for r in results:
        r["own_repos"] = own_map.get(r["id"], [])
        r["contrib_repos"] = contrib_map.get(r["id"], [])

_EMAIL_OK = ("available", "inferred", "found")

_CHINESE_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def _has_chinese(text: str) -> bool:
    return bool(_CHINESE_RE.search(text))


def _author_row_to_dict(row) -> dict:
    email = row.email or ""
    return {
        "id": str(row.id),
        "name": row.name or "",
        "affiliation": row.affiliation or "",
        "topics": row.topics or [],
        "paper_count": row.paper_count or 0,
        "citation_count": row.citation_count or 0,
        "h_index": row.h_index,
        "has_email": bool(email) and row.email_status in _EMAIL_OK,
        "email": email,
        "email_status": row.email_status or "missing",
        "email_verified": bool(getattr(row, 'email_verified', False)) and bool(email),
        "llm_verified": getattr(row, 'llm_verified', None),
        "llm_score": getattr(row, 'llm_score', None),
        "llm_evaluation": getattr(row, 'llm_evaluation', "") or "",
        "llm_match_reason": getattr(row, 'llm_match_reason', "") or "",
        "skill_tags": getattr(row, 'skill_tags', None) or {},
        "recent_papers": [],
        "coauthors": [],
    }


async def _enrich_papers(session: AsyncSession, results: list[dict]):
    for r in results:
        rows = await session.execute(
            text("""
                SELECT p.title, p.year, p.venue, p.url, p.citation_count, p.abstract
                FROM papers p
                JOIN author_papers ap ON p.id = ap.paper_id
                WHERE ap.author_id = :aid
                ORDER BY p.year DESC
            """),
            {"aid": r["id"]},
        )
        r["recent_papers"] = [
            {"title": row.title, "year": row.year, "venue": row.venue, "url": row.url or "",
             "citation_count": row.citation_count or 0, "abstract": (row.abstract or "")[:200] if row.abstract else ""}
            for row in rows.all()
        ]


def _email_filter(email_only: bool) -> str:
    if email_only:
        return " AND a.email IS NOT NULL AND a.email != ''"
    return ""


async def fulltext_search(
    session: AsyncSession, query: str, limit: int = 20,
    min_papers: int = 0, sort_by: str = "relevance", email_only: bool = False,
) -> list[dict]:
    if _has_chinese(query):
        return []

    order_clause = "a.citation_count DESC, rank DESC" if sort_by == "citation_count" else "rank DESC"
    ef = _email_filter(email_only)
    rows = (await session.execute(text(f"""
        SELECT DISTINCT ON (a.id)
            a.id, a.name, ins.name as affiliation,
            a.keywords as topics,
            a.paper_count, a.citation_count, a.h_index,
            a.email, a.email_status, a.email_verified,
            a.llm_verified, a.llm_score, a.llm_evaluation, a.llm_match_reason, a.skill_tags,
            ts_rank(p.search_tsv, plainto_tsquery('english', :q)) AS rank
        FROM papers p
        JOIN author_papers ap ON ap.paper_id = p.id
        JOIN authors a ON a.id = ap.author_id
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE p.search_tsv @@ plainto_tsquery('english', :q){ef}
        ORDER BY a.id, {order_clause}
        LIMIT :lim
    """), {"q": query, "lim": limit})).all()
    results = [_author_row_to_dict(r) for r in rows if r.paper_count >= min_papers]
    await _enrich_papers(session, results)
    return results


async def candidate_vector_search(
    session: AsyncSession, embedding: list[float], source_type: str,
    limit: int = 20, email_only: bool = False, offset: int = 0,
    similarity_threshold: float = 0.45,
) -> tuple[list[dict], int]:
    emb_str = "[" + ",".join(str(v) for v in embedding) + "]"
    ef = " AND ce.email IS NOT NULL AND ce.email != ''" if email_only else ""
    count = (await session.execute(text(f"""
        SELECT COUNT(*) FROM (
            SELECT 1 - (ce.embedding <=> '{emb_str}'::vector) AS similarity
            FROM candidate_embeddings ce
            WHERE ce.source_type = :source_type{ef}
        ) sub WHERE sub.similarity > :threshold
    """), {"source_type": source_type, "threshold": similarity_threshold})).scalar() or 0

    rows = (await session.execute(text(f"""
        SELECT ce.id, ce.source_type, ce.source_id, ce.email, ce.name, ce.summary_text,
               1 - (ce.embedding <=> '{emb_str}'::vector) AS similarity
        FROM candidate_embeddings ce
        WHERE ce.source_type = :source_type{ef}
          AND 1 - (ce.embedding <=> '{emb_str}'::vector) > :threshold
        ORDER BY similarity DESC
        LIMIT :lim OFFSET :off
    """), {"source_type": source_type, "threshold": similarity_threshold, "lim": limit, "off": offset})).all()

    if not rows:
        return [], count

    if source_type == "papers":
        ids = [str(r.source_id) for r in rows]
        if not ids:
            return [], count
        author_rows = (await session.execute(text(f"""
            SELECT a.id, a.name, a.keywords, a.paper_count, a.citation_count,
                   a.h_index, a.email, a.email_status, a.email_verified,
                   a.llm_verified, a.llm_score, a.llm_evaluation, a.llm_match_reason, a.skill_tags,
                   COALESCE(a.inferred_company, '') as inferred_company,
                   COALESCE(ins.name, '') as affiliation
            FROM authors a
            LEFT JOIN institutions ins ON ins.id = a.institution_id
            WHERE a.id = ANY(:ids)
        """), {"ids": ids})).all()
        id_map = {str(r.id): r for r in author_rows}
        results = []
        for r in rows:
            aid = str(r.source_id)
            ar = id_map.get(aid)
            if not ar:
                continue
            email = ar.email or ""
            results.append({
                "id": aid,
                "name": ar.name or "",
                "affiliation": ar.affiliation or "",
                "email": email,
                "topics": ar.keywords or [],
                "paper_count": ar.paper_count or 0,
                "citation_count": ar.citation_count or 0,
                "h_index": ar.h_index,
                "has_email": bool(email) and (ar.email_status or "missing") in ("available", "inferred", "found"),
                "email_status": ar.email_status or "missing",
                "email_verified": bool(getattr(ar, 'email_verified', False)) and bool(email),
                "inferred_company": ar.inferred_company or "",
                "llm_verified": ar.llm_verified if hasattr(ar, 'llm_verified') else None,
                "llm_score": ar.llm_score if hasattr(ar, 'llm_score') else None,
                "llm_evaluation": (ar.llm_evaluation or "") if hasattr(ar, 'llm_evaluation') else "",
                "llm_match_reason": (ar.llm_match_reason or "") if hasattr(ar, 'llm_match_reason') else "",
                "skill_tags": (ar.skill_tags or {}) if hasattr(ar, 'skill_tags') else {},
                "recent_papers": [],
                "coauthors": [],
            })
        await _enrich_papers(session, results)
        return results, count

    if source_type == "github":
        ids = [str(r.source_id) for r in rows]
        if not ids:
            return [], count
        g_rows = (await session.execute(text(f"""
            SELECT id, email, name, github_id, github_username, github_url,
                   avatar_url, company, blog, location, bio,
                   search_query, search_mode, repo_names, repos, commit_count,
                   llm_verified, llm_evaluation, llm_match_reason,
                   sub_category, verified_at, inferred_company,
                   skill_tags, llm_score,
                   followers, public_repos, hireable, account_created_at, twitter_username
            FROM github_authors
            WHERE id = ANY(:ids)
        """), {"ids": ids})).all()
        id_map = {str(r[0]): r for r in g_rows}
        results = []
        for r in rows:
            aid = str(r.source_id)
            gr = id_map.get(aid)
            if not gr:
                continue
            results.append({
                "id": str(gr[0]),
                "email": gr[1] or "",
                "name": gr[2] or "",
                "github_id": gr[3],
                "github_username": gr[4] or "",
                "github_url": gr[5] or "",
                "avatar_url": gr[6] or "",
                "company": gr[7] or "",
                "blog": gr[8] or "",
                "location": gr[9] or "",
                "bio": gr[10] or "",
                "search_query": gr[11] or "",
                "search_mode": gr[12] or "",
                "repo_names": gr[13] or [],
                "repos": gr[14] if gr[14] else {},
                "commit_count": gr[15] or 0,
                "llm_verified": gr[16] if gr[16] is not None else None,
                "llm_evaluation": gr[17] or "",
                "llm_match_reason": gr[18] or "",
                "sub_category": gr[19] or "",
                "verified_at": gr[20].isoformat() if gr[20] else None,
                "inferred_company": gr[21] or "",
                "skill_tags": gr[22] if gr[22] else {},
                "llm_score": gr[23] if gr[23] is not None else None,
                "followers": gr[24] if gr[24] is not None else 0,
                "public_repos": gr[25] if gr[25] is not None else 0,
                "hireable": gr[26] if gr[26] is not None else None,
                "account_created_at": gr[27].isoformat() if gr[27] else None,
                "twitter_username": gr[28] or "",
            })
        await _enrich_github_repos(session, results)
        return results, count

    return [], count


def _preprocess_for_websearch(query: str) -> str:
    """Preprocess query for websearch_to_tsquery.

    User input          → preprocessed                    → semantics
    ----------------------------------------------------------------
    geometric algorithm → geometric OR algorithm          → OR (any word)
    +geometric +algorithm→ geometric algorithm             → AND (both, stripped +)
    -cad                → -cad                             → NOT
    "exact phrase" word → "exact phrase" OR word          → phrase + word
    "p1" "p2"           → "p1" "p2"                       → both phrases (AND via websearch)
    "p1" OR "p2"        → "p1" OR "p2"                    → either phrase
    """
    in_quote = False
    parts: list[str] = []
    buf = ""
    for ch in query:
        if ch == '"':
            in_quote = not in_quote
            buf += ch
        elif ch == ' ' and not in_quote:
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    if buf:
        parts.append(buf)

    # Detect which parts form AND groups (consecutive +prefix tokens)
    has_plus = [p.startswith('+') for p in parts]

    result: list[str] = []
    for i, part in enumerate(parts):
        cleaned = part[1:] if part.startswith('+') else part
        result.append(cleaned)
        if i < len(parts) - 1:
            nxt = parts[i + 1]
            skip_or = nxt.upper() == 'OR' or nxt.startswith('"') or nxt.startswith('-')
            if not skip_or and not (has_plus[i] and has_plus[i + 1]):
                result.append('OR')
    return ' '.join(result)


async def fulltext_candidate_search(
    session: AsyncSession, query: str, source_type: str,
    limit: int = 20, email_only: bool = False, offset: int = 0,
) -> tuple[list[dict], int]:
    if _has_chinese(query):
        return [], 0

    tsq_query = _preprocess_for_websearch(query)
    ef = " AND ce.email IS NOT NULL AND ce.email != ''" if email_only else ""
    tsq = "websearch_to_tsquery('english', :q)"

    count = (await session.execute(text(f"""
        SELECT COUNT(*) FROM candidate_embeddings ce
        WHERE ce.source_type = :source_type{ef}
          AND ce.summary_tsv @@ {tsq}
    """), {"source_type": source_type, "q": tsq_query})).scalar() or 0

    rows = (await session.execute(text(f"""
        SELECT ce.id, ce.source_type, ce.source_id, ce.email, ce.name, ce.summary_text,
               ts_rank(ce.summary_tsv, {tsq}) AS rank
        FROM candidate_embeddings ce
        WHERE ce.source_type = :source_type{ef}
          AND ce.summary_tsv @@ {tsq}
        ORDER BY rank DESC
        LIMIT :lim OFFSET :off
    """), {"source_type": source_type, "q": tsq_query, "lim": limit, "off": offset})).all()

    if not rows:
        return [], count

    if source_type == "papers":
        ids = [str(r.source_id) for r in rows]
        if not ids:
            return [], count
        author_rows = (await session.execute(text(f"""
            SELECT a.id, a.name, a.keywords, a.paper_count, a.citation_count,
                   a.h_index, a.email, a.email_status, a.email_verified,
                   a.llm_verified, a.llm_score, a.llm_evaluation, a.llm_match_reason, a.skill_tags,
                   COALESCE(a.inferred_company, '') as inferred_company,
                   COALESCE(ins.name, '') as affiliation
            FROM authors a
            LEFT JOIN institutions ins ON ins.id = a.institution_id
            WHERE a.id = ANY(:ids)
        """), {"ids": ids})).all()
        id_map = {str(r.id): r for r in author_rows}
        results = []
        for r in rows:
            aid = str(r.source_id)
            ar = id_map.get(aid)
            if not ar:
                continue
            email = ar.email or ""
            results.append({
                "id": aid,
                "name": ar.name or "",
                "affiliation": ar.affiliation or "",
                "email": email,
                "topics": ar.keywords or [],
                "paper_count": ar.paper_count or 0,
                "citation_count": ar.citation_count or 0,
                "h_index": ar.h_index,
                "has_email": bool(email) and (ar.email_status or "missing") in ("available", "inferred", "found"),
                "email_status": ar.email_status or "missing",
                "email_verified": bool(getattr(ar, 'email_verified', False)) and bool(email),
                "inferred_company": ar.inferred_company or "",
                "llm_verified": ar.llm_verified if hasattr(ar, 'llm_verified') else None,
                "llm_score": ar.llm_score if hasattr(ar, 'llm_score') else None,
                "llm_evaluation": (ar.llm_evaluation or "") if hasattr(ar, 'llm_evaluation') else "",
                "llm_match_reason": (ar.llm_match_reason or "") if hasattr(ar, 'llm_match_reason') else "",
                "skill_tags": (ar.skill_tags or {}) if hasattr(ar, 'skill_tags') else {},
                "recent_papers": [],
                "coauthors": [],
            })
        await _enrich_papers(session, results)
        return results, count

    if source_type == "github":
        ids = [str(r.source_id) for r in rows]
        if not ids:
            return [], count
        g_rows = (await session.execute(text(f"""
            SELECT id, email, name, github_id, github_username, github_url,
                   avatar_url, company, blog, location, bio,
                   search_query, search_mode, repo_names, repos, commit_count,
                   llm_verified, llm_evaluation, llm_match_reason,
                   sub_category, verified_at, inferred_company,
                   skill_tags, llm_score,
                   followers, public_repos, hireable, account_created_at, twitter_username
            FROM github_authors
            WHERE id = ANY(:ids)
        """), {"ids": ids})).all()
        id_map = {str(r[0]): r for r in g_rows}
        results = []
        for r in rows:
            aid = str(r.source_id)
            gr = id_map.get(aid)
            if not gr:
                continue
            results.append({
                "id": str(gr[0]),
                "email": gr[1] or "",
                "name": gr[2] or "",
                "github_id": gr[3],
                "github_username": gr[4] or "",
                "github_url": gr[5] or "",
                "avatar_url": gr[6] or "",
                "company": gr[7] or "",
                "blog": gr[8] or "",
                "location": gr[9] or "",
                "bio": gr[10] or "",
                "search_query": gr[11] or "",
                "search_mode": gr[12] or "",
                "repo_names": gr[13] or [],
                "repos": gr[14] if gr[14] else {},
                "commit_count": gr[15] or 0,
                "llm_verified": gr[16] if gr[16] is not None else None,
                "llm_evaluation": gr[17] or "",
                "llm_match_reason": gr[18] or "",
                "sub_category": gr[19] or "",
                "verified_at": gr[20].isoformat() if gr[20] else None,
                "inferred_company": gr[21] or "",
                "skill_tags": gr[22] if gr[22] else {},
                "llm_score": gr[23] if gr[23] is not None else None,
                "followers": gr[24] if gr[24] is not None else 0,
                "public_repos": gr[25] if gr[25] is not None else 0,
                "hireable": gr[26] if gr[26] is not None else None,
                "account_created_at": gr[27].isoformat() if gr[27] else None,
                "twitter_username": gr[28] or "",
            })
        await _enrich_github_repos(session, results)
        return results, count

    return [], count


async def vector_search(
    session: AsyncSession, embedding: list[float], limit: int = 20,
    email_only: bool = False,
) -> list[dict]:
    ef = _email_filter(email_only)
    emb_str = "[" + ",".join(str(v) for v in embedding) + "]"
    rows = (await session.execute(text(f"""
        SELECT DISTINCT ON (a.id)
            a.id, a.name, ins.name as affiliation,
            a.keywords as topics,
            a.paper_count, a.citation_count, a.h_index,
            a.email, a.email_status, a.email_verified,
            a.llm_verified, a.llm_score, a.llm_evaluation, a.llm_match_reason, a.skill_tags,
            1 - (p.embedding <=> '{emb_str}'::vector) AS similarity
        FROM papers p
        JOIN author_papers ap ON ap.paper_id = p.id
        JOIN authors a ON a.id = ap.author_id
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE p.embedding IS NOT NULL{ef}
        ORDER BY a.id, similarity DESC
        LIMIT :lim
    """), {"lim": limit})).all()
    results = [_author_row_to_dict(r) for r in rows]
    await _enrich_papers(session, results)
    return results
