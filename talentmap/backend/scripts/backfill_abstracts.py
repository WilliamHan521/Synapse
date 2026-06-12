import asyncio
import logging
import time
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import httpx
import xml.etree.ElementTree as ET
from typing import Optional
from sqlalchemy import text
from models.base import engine
from models.database import Paper

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom"}
BATCH_SIZE = 50
RATE_LIMIT_SECONDS = 3.0


def _parse_arxiv_xml(xml_text: str) -> dict[str, str]:
    root = ET.fromstring(xml_text)
    result = {}
    for entry in root.findall("atom:entry", ARXIV_NS):
        full_id = entry.find("atom:id", ARXIV_NS)
        if full_id is None or not full_id.text:
            continue
        arxiv_id = full_id.text.split("/")[-1]
        base_id = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id
        summary_el = entry.find("atom:summary", ARXIV_NS)
        if summary_el is not None and summary_el.text:
            result[base_id] = summary_el.text.strip().replace("\n", " ")
    return result


async def fetch_abstracts_batch(arxiv_ids: list[str]) -> dict[str, str]:
    id_list = ",".join(arxiv_ids)
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(ARXIV_API_URL, params={"id_list": id_list})
        resp.raise_for_status()
        return _parse_arxiv_xml(resp.text)


async def backfill_abstracts(limit: Optional[int] = None):
    start = time.time()
    async with engine.begin() as conn:
        query = (
            text("SELECT id, arxiv_id FROM papers WHERE abstract IS NULL AND arxiv_id IS NOT NULL ORDER BY created_at DESC")
            if not limit
            else text(f"SELECT id, arxiv_id FROM papers WHERE abstract IS NULL AND arxiv_id IS NOT NULL ORDER BY created_at DESC LIMIT {limit}")
        )
        result = await conn.execute(query)
        rows = result.all()

    if not rows:
        logger.info("No papers need abstract backfill.")
        return

    logger.info(f"Found {len(rows)} papers with missing abstracts.")
    all_ids = [r.arxiv_id for r in rows if r.arxiv_id]
    total_batches = (len(all_ids) + BATCH_SIZE - 1) // BATCH_SIZE
    updated = 0

    for i in range(0, len(all_ids), BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
        batch = all_ids[i:i + BATCH_SIZE]
        try:
            abstracts = await fetch_abstracts_batch(batch)
        except Exception as e:
            logger.error(f"Batch {batch_num}/{total_batches} failed: {e}")
            await asyncio.sleep(RATE_LIMIT_SECONDS)
            continue

        for row in rows[i:i + BATCH_SIZE]:
            abstract = abstracts.get(row.arxiv_id)
            if abstract:
                async with engine.begin() as conn:
                    await conn.execute(
                        text("UPDATE papers SET abstract = :abstract WHERE id = :id"),
                        {"abstract": abstract, "id": row.id},
                    )
                updated += 1

        elapsed = time.time() - start
        logger.info(f"Batch {batch_num}/{total_batches}: {updated}/{min(i + BATCH_SIZE, len(all_ids))} filled ({elapsed:.1f}s)")

        if i + BATCH_SIZE < len(all_ids):
            await asyncio.sleep(RATE_LIMIT_SECONDS)

    logger.info(f"Done. {updated}/{len(all_ids)} abstracts backfilled ({time.time() - start:.1f}s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill missing paper abstracts from arXiv API")
    parser.add_argument("--limit", type=int, default=None, help="Max papers to process")
    parser.add_argument("--all", action="store_true", help="Process all papers")
    args = parser.parse_args()

    if not args.all and args.limit is None:
        parser.print_help()
        print("\nError: specify --limit N or --all")
        exit(1)

    asyncio.run(backfill_abstracts(limit=None if args.all else args.limit))
