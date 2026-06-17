import sys
import asyncio
import logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import async_session

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


def _build_summary(name: str, affiliations: list, h_index: int, citations: int, paper_count: int, keywords: list, papers: list) -> str:
    parts = [
        f"Name: {name}",
        f"Affiliations: {affiliations or []}",
        f"h-index: {h_index or 0} | Citations: {citations or 0} | Papers: {paper_count or 0}",
        f"Topics: {keywords or []}",
    ]
    for p in papers[:5]:
        title = (p[0] or "")[:200]
        venue = (p[1] or "")[:80]
        abstract = (p[3] or "")[:300] if len(p) > 3 else ""
        cite_count = p[2] or 0
        parts.append(f"Paper: \"{title}\" — {venue} ({p[4] or ''}), cites: {cite_count}")
        if abstract:
            parts.append(f"Abstract: {abstract}")
    return "\n".join(parts)[:8000]


async def rebuild_embeddings():
    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT ce.id, ce.source_id, a.name, a.affiliations,
                       a.h_index, a.citation_count, a.paper_count, a.keywords
                FROM candidate_embeddings ce
                JOIN authors a ON a.id = ce.source_id
                WHERE ce.source_type = 'papers'
                ORDER BY ce.id
            """)
        )
        entries = rows.all()

    total = len(entries)
    updated = 0
    logger.info(f"待重建: {total} 条 candidate_embeddings")

    for i, (ce_id, author_id, name, affiliations, h_index, citations, paper_count, keywords) in enumerate(entries):
        try:
            async with async_session() as session:
                paper_rows = await session.execute(
                    text("""
                        SELECT p.title, p.venue, p.citation_count, p.abstract, p.year
                        FROM papers p
                        JOIN author_papers ap ON ap.paper_id = p.id
                        WHERE ap.author_id = :aid
                        ORDER BY p.citation_count DESC
                        LIMIT 5
                    """),
                    {"aid": author_id},
                )
                papers = paper_rows.all()

            summary = _build_summary(
                name=name or "",
                affiliations=affiliations or [],
                h_index=h_index,
                citations=citations,
                paper_count=paper_count,
                keywords=keywords or [],
                papers=[(r[0], r[1], r[2], r[3], r[4]) for r in papers],
            )

            async with async_session() as session:
                await session.execute(
                    text("UPDATE candidate_embeddings SET summary_text = :s, updated_at = NOW() WHERE id = :id"),
                    {"s": summary, "id": ce_id},
                )
                await session.commit()

            updated += 1
            if (i + 1) % 100 == 0 or i == total - 1:
                logger.info(f"  进度: {i+1}/{total} | 已重建: {updated}")

        except Exception as e:
            logger.warning(f"  [{i+1}/{total}] {name} 失败: {e}")

    logger.info(f"完成: {total} 条处理, {updated} 条已重建")


async def main():
    logger.info("=== 重建 candidate_embeddings summary_text ===")
    await rebuild_embeddings()
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
