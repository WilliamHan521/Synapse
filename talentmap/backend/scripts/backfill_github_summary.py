"""回填已验证 GitHub 候选人的 candidate_embeddings.summary_text

用法:
    python scripts/backfill_github_summary.py
"""
import sys
import asyncio
import logging
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import async_session
from services.backfill_service import _build_github_summary

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


async def backfill_verified_summary():
    async with async_session() as session:
        rows = await session.execute(text("""
            SELECT id, email, name, company, bio, location, repos, commit_count,
                   llm_match_reason, sub_category, llm_evaluation, skill_tags
            FROM github_authors
            WHERE llm_verified IS NOT NULL
            ORDER BY verified_at DESC
        """))
        entries = rows.all()

    total = len(entries)
    updated = 0
    logger.info(f"已验证 GitHub 候选人: {total} 条，开始回填 summary_text")

    for i, row in enumerate(entries):
        try:
            summary = _build_github_summary(
                row.name or "", row.company or "", row.bio or "", row.location or "",
                row.repos or {}, row.commit_count or 0,
                row.llm_match_reason or "", row.sub_category or "", row.llm_evaluation or "",
                row.skill_tags,
            )[:8000]

            if not summary.strip():
                continue

            async with async_session() as session:
                await session.execute(
                    text("""
                        INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text)
                        VALUES (:id, 'github', :sid, :email, :name, :s)
                        ON CONFLICT (source_type, source_id) DO UPDATE
                        SET summary_text = EXCLUDED.summary_text, updated_at = NOW()
                    """),
                    {
                        "id": uuid4(),
                        "sid": row.id,
                        "email": row.email,
                        "name": row.name or "",
                        "s": summary,
                    },
                )
                await session.commit()

            updated += 1
            if (i + 1) % 50 == 0 or i == total - 1:
                logger.info(f"  进度: {i + 1}/{total} | 已更新: {updated}")

        except Exception as e:
            logger.warning(f"  [{i + 1}/{total}] {row.name or row.email} 失败: {e}")

    logger.info(f"回填完成: {total} 条处理, {updated} 条已更新")


async def main():
    logger.info("=== 回填已验证 GitHub 候选人 summary_text ===")
    await backfill_verified_summary()
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
