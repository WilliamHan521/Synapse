import logging
import re
import time
import uuid
from sqlalchemy import text
from models.base import engine
from services.embedding_service import embed_batch

_CJK = r'\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff'
_CJK_BEFORE_LATIN = re.compile(rf'(?<=[{_CJK}])(?=[a-zA-Z0-9])')
_LATIN_BEFORE_CJK = re.compile(rf'(?<=[a-zA-Z0-9])(?=[{_CJK}])')


def normalize_cjk_latin(text: str) -> str:
    text = _CJK_BEFORE_LATIN.sub(' ', text)
    text = _LATIN_BEFORE_CJK.sub(' ', text)
    return text

logger = logging.getLogger(__name__)
BATCH_SIZE = 10


def _build_papers_summary(name, keywords, institution, inferred_company, papers, sub_category="", llm_match_reason="", llm_evaluation="", skill_tags=None):
    parts = [f"Name: {name or ''}."]
    if sub_category:
        parts.append(f" Category: {sub_category}.")
    if keywords:
        parts.append(f" Keywords: {', '.join(keywords)}.")
    if institution:
        parts.append(f" Institution: {institution}.")
    if inferred_company:
        parts.append(f" Company: {inferred_company}.")
    if papers:
        items = []
        for p in papers[:15]:
            title = (p.get("title") or "")[:200]
            year = p.get("year") or ""
            venue = (p.get("venue") or "")[:80]
            abstract = (p.get("abstract") or "")[:500]
            items.append(f'"{title}" ({year}, {venue}) — abstract: {abstract}')
        parts.append(f" Papers: {'; '.join(items)}.")
    if llm_match_reason:
        parts.append(f" AI match: {llm_match_reason}.")
    if llm_evaluation:
        parts.append(f" Evaluation: {llm_evaluation}.")
    if skill_tags:
        all_tags = skill_tags.get("cn", []) + skill_tags.get("en", [])
        if all_tags:
            parts.append(f" Tags: {', '.join(all_tags)}.")
    return normalize_cjk_latin("".join(parts))


def _build_github_summary(name, company, bio, location, repos, commit_count, llm_match_reason, sub_category="", llm_evaluation="", skill_tags=None):
    parts = [f"Name: {name or ''}."]
    if sub_category:
        parts.append(f" Category: {sub_category}.")
    if company:
        parts.append(f" Company: {company}.")
    if bio:
        parts.append(f" Bio: {bio}.")
    if location:
        parts.append(f" Location: {location}.")
    if repos:
        items = []
        for rname, info in list(repos.items())[:10]:
            desc = ""
            stars = 0
            if isinstance(info, dict):
                desc = (info.get("description") or "")[:100]
                stars = info.get("stars") or 0
                lang = info.get("language") or ""
                topics = info.get("topics") or []
                suffix = f" [{lang}]" if lang else ""
                if topics:
                    suffix += f" ({', '.join(topics[:5])})"
            items.append(f"{rname} ★{stars}{suffix} — {desc}")
        parts.append(f" Repos: {'; '.join(items)}.")
    if commit_count:
        parts.append(f" Commits: {commit_count}.")
    if llm_match_reason:
        parts.append(f" AI match: {llm_match_reason}.")
    if llm_evaluation:
        parts.append(f" Evaluation: {llm_evaluation}.")
    if skill_tags:
        all_tags = skill_tags.get("cn", []) + skill_tags.get("en", [])
        if all_tags:
            parts.append(f" Tags: {', '.join(all_tags)}.")
    return normalize_cjk_latin("".join(parts))


async def full_backfill() -> dict:
    start = time.time()
    result = {"papers": 0, "github": 0}

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT a.id, a.name, a.keywords, a.email,
                   COALESCE(a.inferred_company, '') AS inferred_company,
                   COALESCE(ins.name, '') AS institution,
                   COALESCE(ac.sub_category, '') AS sub_category,
                   a.llm_match_reason, a.llm_evaluation, a.skill_tags
            FROM authors a
            LEFT JOIN institutions ins ON ins.id = a.institution_id
            LEFT JOIN author_categories ac ON ac.author_id = a.id
            WHERE a.email IS NOT NULL AND a.email != ''
              AND NOT EXISTS (
                  SELECT 1 FROM candidate_embeddings ce
                  WHERE ce.source_type = 'papers' AND ce.source_id = a.id
                  AND ce.embedding IS NOT NULL
              )
            ORDER BY a.citation_count DESC
        """))).all()

    if rows:
        logger.info(f"Found {len(rows)} paper-source candidates to process.")
        for i in range(0, len(rows), BATCH_SIZE):
            batch = rows[i:i + BATCH_SIZE]
            author_ids = [str(r.id) for r in batch]

            async with engine.begin() as conn:
                paper_rows = (await conn.execute(text("""
                    SELECT ap.author_id, p.title, p.year, p.venue, p.abstract
                    FROM author_papers ap
                    JOIN papers p ON p.id = ap.paper_id
                    WHERE ap.author_id = ANY(:ids)
                    ORDER BY p.year DESC
                """), {"ids": author_ids})).all()

            papers_map = {}
            for pr in paper_rows:
                aid = str(pr[0])
                if aid not in papers_map:
                    papers_map[aid] = []
                papers_map[aid].append({"title": pr[1] or "", "year": pr[2] or "", "venue": pr[3] or "", "abstract": pr[4] or ""})

            records = []
            texts = []
            for row in batch:
                aid = str(row.id)
                summary = _build_papers_summary(row.name or "", row.keywords or [], row.institution or "", row.inferred_company or "", papers_map.get(aid, []), row.sub_category or "", row.llm_match_reason or "", row.llm_evaluation or "", row.skill_tags)[:8000]
                if summary.strip():
                    texts.append(summary)
                    records.append((aid, row.email, row.name or "", summary))

            if not texts:
                continue

            try:
                embeddings = await embed_batch(texts)
            except Exception as e:
                logger.error(f"Papers batch {i // BATCH_SIZE + 1} embedding API failed: {e}")
                continue

            async with engine.begin() as conn:
                for (aid, email, name, summary), vec in zip(records, embeddings):
                    vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                    rid = str(uuid.uuid4())
                    await conn.execute(
                        text(f"""
                            INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text, embedding)
                            VALUES ('{rid}', 'papers', :sid, :email, :name, :summary, '{vec_str}'::vector)
                            ON CONFLICT (source_type, source_id) DO UPDATE
                            SET email = EXCLUDED.email, name = EXCLUDED.name,
                                summary_text = EXCLUDED.summary_text, embedding = EXCLUDED.embedding,
                                updated_at = NOW()
                        """),
                        {"sid": aid, "email": email, "name": name, "summary": summary},
                    )
            result["papers"] += len(records)
            logger.info(f"Papers: {result['papers']}/{min(i + BATCH_SIZE, len(rows))} done")

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT id, email, name, company, bio, location, repos, commit_count, llm_match_reason, sub_category, llm_evaluation
            FROM github_authors
            WHERE email IS NOT NULL AND email != ''
              AND NOT EXISTS (
                  SELECT 1 FROM candidate_embeddings ce
                  WHERE ce.source_type = 'github' AND ce.source_id = github_authors.id
                  AND ce.embedding IS NOT NULL
              )
            ORDER BY commit_count DESC
        """))).all()

    if rows:
        logger.info(f"Found {len(rows)} github-source candidates to process.")
        for i in range(0, len(rows), BATCH_SIZE):
            batch = rows[i:i + BATCH_SIZE]
            records = []
            texts = []
            for row in batch:
                summary = _build_github_summary(row.name or "", row.company or "", row.bio or "", row.location or "", row.repos or {}, row.commit_count or 0, row.llm_match_reason or "", row.sub_category or "", row.llm_evaluation or "", row.skill_tags)[:8000]
                if summary.strip():
                    texts.append(summary)
                    records.append((str(row.id), row.email, row.name or "", summary))

            if not texts:
                continue

            try:
                embeddings = await embed_batch(texts)
            except Exception as e:
                logger.error(f"github batch {i // BATCH_SIZE + 1} embedding API failed: {e}")
                continue

            async with engine.begin() as conn:
                for (gid, email, name, summary), vec in zip(records, embeddings):
                    vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                    rid = str(uuid.uuid4())
                    await conn.execute(
                        text(f"""
                            INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text, embedding)
                            VALUES ('{rid}', 'github', :sid, :email, :name, :summary, '{vec_str}'::vector)
                            ON CONFLICT (source_type, source_id) DO UPDATE
                            SET email = EXCLUDED.email, name = EXCLUDED.name,
                                summary_text = EXCLUDED.summary_text, embedding = EXCLUDED.embedding,
                                updated_at = NOW()
                        """),
                        {"sid": gid, "email": email, "name": name, "summary": summary},
                    )
            result["github"] += len(records)
            logger.info(f"github: {result['github']}/{min(i + BATCH_SIZE, len(rows))} done")

    elapsed = time.time() - start
    logger.info(f"Backfill done: {result['papers']} papers, {result['github']} github ({elapsed:.1f}s)")
    return result
