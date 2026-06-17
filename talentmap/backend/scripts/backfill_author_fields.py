import sys
import asyncio
import logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import async_session
from services.s2_client import get_author

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


async def backfill_authors():
    async with async_session() as session:
        rows = await session.execute(
            text("SELECT id, s2_author_id, name FROM authors WHERE s2_author_id IS NOT NULL ORDER BY last_updated ASC NULLS FIRST")
        )
        authors = rows.all()

    total = len(authors)
    updated = 0
    logger.info(f"待处理: {total} 位 author")

    for i, (author_id, s2_id, name) in enumerate(authors):
        try:
            data = await get_author(s2_id)
            if not data:
                logger.warning(f"  [{i+1}/{total}] {name}: S2 返回空")
                continue

            updates = {}
            affils = data.get("affiliations")
            if affils:
                updates["affiliations"] = affils

            homepage = data.get("homepage")
            if homepage:
                updates["homepage_url"] = homepage

            citations = data.get("citationCount")
            if citations is not None:
                updates["citation_count"] = citations

            h_idx = data.get("hIndex")
            if h_idx is not None:
                updates["h_index"] = h_idx

            if not updates:
                continue

            set_clause = ", ".join(
                f"{k} = :{k}" for k in updates
            )
            updates["id"] = author_id

            async with async_session() as session:
                await session.execute(
                    text(f"UPDATE authors SET {set_clause}, last_updated = NOW() WHERE id = :id"),
                    updates,
                )
                await session.commit()

            updated += 1
            if (i + 1) % 50 == 0 or i == total - 1:
                logger.info(f"  进度: {i+1}/{total} | 已更新: {updated}")

        except Exception as e:
            logger.warning(f"  [{i+1}/{total}] {name} 失败: {e}")

    logger.info(f"完成: {total} 位处理, {updated} 位已更新")


async def main():
    logger.info("=== 回填 author 字段 (affiliations, homepage, citation_count, h_index) ===")
    await backfill_authors()
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
