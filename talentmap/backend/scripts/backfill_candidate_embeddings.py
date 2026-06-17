import asyncio
import uuid
import logging
import time
import argparse
import sys
from typing import Optional
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import text
from models.base import engine
from services.embedding_service import embed_batch

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BATCH_SIZE = 10


def _build_papers_summary(
    name: str,
    keywords: list[str],
    institution: str,
    inferred_company: str,
    papers: list[dict],
    sub_category: str = "",
) -> str:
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
    return "".join(parts)


def _build_github_summary(
    name: str,
    company: str,
    bio: str,
    location: str,
    repos: dict,
    commit_count: int,
    llm_match_reason: str,
    sub_category: str = "",
    llm_evaluation: str = "",
    skill_tags: Optional[dict] = None,
) -> str:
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
    return "".join(parts)


async def _process_papers(all_mode: bool, limit: Optional[int]) -> int:
    start = time.time()

    if all_mode:
        where_extra = ""
    else:
        where_extra = """
            AND NOT EXISTS (
                SELECT 1 FROM candidate_embeddings ce
                WHERE ce.source_type = 'papers' AND ce.source_id = a.id
                AND ce.embedding IS NOT NULL
            )
        """

        sql = f"""
            SELECT a.id, a.name, a.keywords, a.email,
                   COALESCE(a.inferred_company, '') AS inferred_company,
                   COALESCE(ins.name, '') AS institution,
                   COALESCE(ac.sub_category, '') AS sub_category
            FROM authors a
            LEFT JOIN institutions ins ON ins.id = a.institution_id
            LEFT JOIN author_categories ac ON ac.author_id = a.id
            WHERE a.email IS NOT NULL AND a.email != ''
            {where_extra}
            ORDER BY a.citation_count DESC
        """
    if limit:
        sql += f" LIMIT {limit}"

    async with engine.begin() as conn:
        rows = (await conn.execute(text(sql))).all()

    if not rows:
        logger.info("No paper-source candidates need embedding.")
        return 0

    logger.info(f"Found {len(rows)} paper-source candidates to process.")
    total_batches = (len(rows) + BATCH_SIZE - 1) // BATCH_SIZE
    processed = 0

    for i in range(0, len(rows), BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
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

        papers_map: dict[str, list[dict]] = {}
        for pr in paper_rows:
            aid = str(pr[0])
            if aid not in papers_map:
                papers_map[aid] = []
            papers_map[aid].append({
                "title": pr[1] or "",
                "year": pr[2] or "",
                "venue": pr[3] or "",
                "abstract": pr[4] or "",
            })

        records = []
        texts = []
        for row in batch:
            aid = str(row.id)
            summary = _build_papers_summary(
                name=row.name or "",
                keywords=row.keywords or [],
                institution=row.institution or "",
                inferred_company=row.inferred_company or "",
                papers=papers_map.get(aid, []),
                sub_category=row.sub_category or "",
            )[:8000]
            if not summary.strip():
                continue
            texts.append(summary)
            records.append((aid, row.email, row.name or "", summary))

        if not texts:
            continue

        try:
            embeddings = await embed_batch(texts)
        except Exception as e:
            logger.error(f"Papers batch {batch_num}/{total_batches} embedding API failed: {e}")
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
                        SET email = EXCLUDED.email,
                            name = EXCLUDED.name,
                            summary_text = EXCLUDED.summary_text,
                            embedding = EXCLUDED.embedding,
                            updated_at = NOW()
                    """),
                    {"sid": aid, "email": email, "name": name, "summary": summary},
                )
        processed += len(records)

        elapsed = time.time() - start
        logger.info(f"Papers batch {batch_num}/{total_batches}: {processed}/{min(i + BATCH_SIZE, len(rows))} embedded ({elapsed:.1f}s)")

    logger.info(f"Papers source done: {processed} candidates ({time.time() - start:.1f}s)")
    return processed


async def _process_github(all_mode: bool, limit: Optional[int]) -> int:
    start = time.time()

    if all_mode:
        where_extra = ""
    else:
        where_extra = """
            AND NOT EXISTS (
                SELECT 1 FROM candidate_embeddings ce
                WHERE ce.source_type = 'github' AND ce.source_id = g.id
                AND ce.embedding IS NOT NULL
            )
        """

    sql = f"""
        SELECT id, email, name, company, bio, location, repos, commit_count, llm_match_reason, sub_category, llm_evaluation
        FROM github_authors g
        WHERE email IS NOT NULL AND email != ''
        {where_extra}
        ORDER BY commit_count DESC
    """
    if limit:
        sql += f" LIMIT {limit}"

    async with engine.begin() as conn:
        rows = (await conn.execute(text(sql))).all()

    if not rows:
        logger.info("No github-source candidates need embedding.")
        return 0

    logger.info(f"Found {len(rows)} github-source candidates to process.")
    total_batches = (len(rows) + BATCH_SIZE - 1) // BATCH_SIZE
    processed = 0

    for i in range(0, len(rows), BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
        batch = rows[i:i + BATCH_SIZE]
        records = []
        texts = []
        for row in batch:
            summary = _build_github_summary(
                name=row.name or "",
                company=row.company or "",
                bio=row.bio or "",
                location=row.location or "",
                repos=row.repos or {},
                commit_count=row.commit_count or 0,
                llm_match_reason=row.llm_match_reason or "",
                sub_category=row.sub_category or "",
                llm_evaluation=row.llm_evaluation or "",
            )[:8000]
            if not summary.strip():
                continue
            texts.append(summary)
            records.append((str(row.id), row.email, row.name or "", summary))

        if not texts:
            continue

        try:
            embeddings = await embed_batch(texts)
        except Exception as e:
            logger.error(f"github batch {batch_num}/{total_batches} embedding API failed: {e}")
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
                        SET email = EXCLUDED.email,
                            name = EXCLUDED.name,
                            summary_text = EXCLUDED.summary_text,
                            embedding = EXCLUDED.embedding,
                            updated_at = NOW()
                    """),
                    {"sid": gid, "email": email, "name": name, "summary": summary},
                )
        processed += len(records)

        elapsed = time.time() - start
        logger.info(f"github batch {batch_num}/{total_batches}: {processed}/{min(i + BATCH_SIZE, len(rows))} embedded ({elapsed:.1f}s)")

    logger.info(f"github source done: {processed} candidates ({time.time() - start:.1f}s)")
    return processed


async def main(all_mode: bool, limit: Optional[int], skip_papers: bool, skip_github: bool):
    total = 0
    if not skip_papers:
        total += await _process_papers(all_mode, limit)
    if not skip_github:
        total += await _process_github(all_mode, limit)
    logger.info(f"All done. Total candidates embedded: {total}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill candidate_embeddings table")
    parser.add_argument("--all", action="store_true", help="Process ALL candidates (default: incremental)")
    parser.add_argument("--limit", type=int, default=None, help="Max candidates per source")
    parser.add_argument("--skip-papers", action="store_true", help="Skip paper-source candidates")
    parser.add_argument("--skip-github", action="store_true", help="Skip github-source candidates")
    args = parser.parse_args()

    asyncio.run(main(
        all_mode=args.all,
        limit=args.limit,
        skip_papers=args.skip_papers,
        skip_github=args.skip_github,
    ))
