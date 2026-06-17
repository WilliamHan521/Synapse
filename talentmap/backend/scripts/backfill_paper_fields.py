import sys
import asyncio
import logging
import httpx
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import async_session
from services.rate_limiter import RateLimiter
from services.arxiv_client import _parse_arxiv_xml

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_s2_rate_limiter = RateLimiter(calls=1, period=1)
S2_BASE_URL = "https://api.semanticscholar.org/graph/v1"
ARXIV_API_URL = "https://export.arxiv.org/api/query"


async def _s2_request(url: str, params: dict) -> dict:
    await _s2_rate_limiter.acquire()
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def backfill_s2_fields():
    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT id, s2_raw->>'paperId' as paper_id, title
                FROM papers
                WHERE s2_raw IS NOT NULL
                  AND s2_raw->>'paperId' IS NOT NULL
                  AND (publication_types IS NULL OR publication_types = '{}' OR tldr IS NULL)
                ORDER BY created_at DESC
            """)
        )
        papers = rows.all()

    total = len(papers)
    updated = 0
    logger.info(f"S2 路: {total} 篇待处理")

    for i, (paper_id, s2_paper_id, title) in enumerate(papers):
        try:
            data = await _s2_request(
                f"{S2_BASE_URL}/paper/{s2_paper_id}",
                {"fields": "paperId,publicationTypes,tldr"},
            )
            if not data:
                continue

            pub_types = data.get("publicationTypes")
            tldr_raw = data.get("tldr")
            tldr = tldr_raw.get("text", "") if isinstance(tldr_raw, dict) else (tldr_raw or "")

            if not pub_types and not tldr:
                continue

            async with async_session() as session:
                if pub_types:
                    await session.execute(
                        text("UPDATE papers SET publication_types = :pt WHERE id = :id"),
                        {"pt": pub_types, "id": paper_id},
                    )
                if tldr:
                    await session.execute(
                        text("UPDATE papers SET tldr = :t WHERE id = :id"),
                        {"t": tldr, "id": paper_id},
                    )
                await session.commit()

            updated += 1
            if (i + 1) % 50 == 0 or i == total - 1:
                logger.info(f"  S2 进度: {i+1}/{total} | 已更新: {updated}")

        except Exception as e:
            logger.warning(f"  [{i+1}/{total}] {title[:40]} S2 失败: {e}")

    logger.info(f"S2 路完成: {updated}/{total}")


async def _fetch_arxiv_by_id(arxiv_id: str) -> bytes:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(ARXIV_API_URL, params={"id_list": arxiv_id, "max_results": 1})
        resp.raise_for_status()
        return resp.content


async def backfill_arxiv_fields():
    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT id, arxiv_id, title
                FROM papers
                WHERE arxiv_id IS NOT NULL
                  AND (arxiv_comment IS NULL AND arxiv_categories IS NULL AND arxiv_doi IS NULL AND published_date IS NULL)
                ORDER BY created_at DESC
            """)
        )
        papers = rows.all()

    total = len(papers)
    updated = 0
    logger.info(f"arXiv 路: {total} 篇待处理")

    for i, (paper_id, arxiv_id, title) in enumerate(papers):
        try:
            xml_data = await _fetch_arxiv_by_id(arxiv_id)
            results = _parse_arxiv_xml(xml_data.decode("utf-8"))
            if not results:
                continue

            info = results[0]
            has_data = any([
                info.get("arxiv_comment"),
                info.get("arxiv_categories"),
                info.get("arxiv_doi"),
                info.get("published_date"),
            ])
            if not has_data:
                continue

            async with async_session() as session:
                if info.get("arxiv_comment"):
                    await session.execute(
                        text("UPDATE papers SET arxiv_comment = :v WHERE id = :id"),
                        {"v": info["arxiv_comment"], "id": paper_id},
                    )
                if info.get("arxiv_categories"):
                    await session.execute(
                        text("UPDATE papers SET arxiv_categories = :v WHERE id = :id"),
                        {"v": info["arxiv_categories"], "id": paper_id},
                    )
                if info.get("arxiv_doi"):
                    await session.execute(
                        text("UPDATE papers SET arxiv_doi = :v WHERE id = :id"),
                        {"v": info["arxiv_doi"], "id": paper_id},
                    )
                if info.get("published_date"):
                    await session.execute(
                        text("UPDATE papers SET published_date = :v WHERE id = :id"),
                        {"v": info["published_date"], "id": paper_id},
                    )
                await session.commit()

            updated += 1
            if (i + 1) % 50 == 0 or i == total - 1:
                logger.info(f"  arXiv 进度: {i+1}/{total} | 已更新: {updated}")

        except Exception as e:
            logger.warning(f"  [{i+1}/{total}] {title[:40]} arXiv 失败: {e}")

    logger.info(f"arXiv 路完成: {updated}/{total}")


async def main():
    logger.info("=== 回填 paper 字段 ===")
    await backfill_s2_fields()
    await backfill_arxiv_fields()
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
