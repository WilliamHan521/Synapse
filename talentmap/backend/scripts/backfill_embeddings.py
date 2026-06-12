import asyncio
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


async def backfill_embeddings(limit: Optional[int] = None):
    start = time.time()
    async with engine.begin() as conn:
        sql = (
            "SELECT id, title, abstract FROM papers WHERE embedding IS NULL"
            " ORDER BY created_at DESC"
        )
        if limit:
            sql += f" LIMIT {limit}"
        result = await conn.execute(text(sql))
        rows = result.all()

    if not rows:
        logger.info("No papers need embedding backfill.")
        return

    logger.info(f"Found {len(rows)} papers without embeddings.")
    total_batches = (len(rows) + BATCH_SIZE - 1) // BATCH_SIZE
    updated = 0

    for i in range(0, len(rows), BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
        batch = rows[i:i + BATCH_SIZE]
        texts = []
        id_map = []
        for row in batch:
            text_to_embed = f"{row.title or ''} {row.abstract or ''}"[:8000]
            if text_to_embed.strip():
                texts.append(text_to_embed)
                id_map.append(row.id)

        if not texts:
            continue

        try:
            embeddings = await embed_batch(texts)
        except Exception as e:
            logger.error(f"Batch {batch_num}/{total_batches} embedding API failed: {e}")
            continue

        async with engine.begin() as conn:
            for paper_id, vec in zip(id_map, embeddings):
                vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                await conn.execute(
                    text(f"UPDATE papers SET embedding = '{vec_str}'::vector WHERE id = :id"),
                    {"id": paper_id},
                )
        updated += len(id_map)

        elapsed = time.time() - start
        logger.info(f"Batch {batch_num}/{total_batches}: {updated}/{min(i + BATCH_SIZE, len(rows))} embedded ({elapsed:.1f}s)")

    logger.info(f"Done. {updated}/{len(rows)} embeddings generated ({time.time() - start:.1f}s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill missing paper embeddings")
    parser.add_argument("--limit", type=int, default=None, help="Max papers to process")
    parser.add_argument("--all", action="store_true", help="Process all papers")
    args = parser.parse_args()

    if not args.all and args.limit is None:
        parser.print_help()
        print("\nError: specify --limit N or --all")
        sys.exit(1)

    asyncio.run(backfill_embeddings(limit=None if args.all else args.limit))
