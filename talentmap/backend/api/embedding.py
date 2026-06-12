import logging
from fastapi import APIRouter
from sqlalchemy import select
from models.base import async_session
from models.database import Paper
from services.embedding_service import embed_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/embedding", tags=["embedding"])


@router.post("/backfill")
async def backfill_embeddings():
    async with async_session() as session:
        result = await session.execute(
            select(Paper).where(Paper.embedding.is_(None))
        )
        papers = result.scalars().all()

        if not papers:
            return {"status": "done", "processed": 0, "message": "no papers with missing embeddings"}

        processed = 0
        failed = 0
        for paper in papers:
            text_to_embed = f"{paper.title or ''} {paper.abstract or ''}"[:8000]
            if not text_to_embed.strip():
                paper.embedding = []
                continue
            try:
                paper.embedding = await embed_text(text_to_embed)
                processed += 1
            except Exception as e:
                logger.error(f"Failed to embed paper {paper.id}: {e}")
                failed += 1
                continue

        await session.commit()

    return {
        "status": "done",
        "processed": processed,
        "failed": failed,
        "total_pending": len(papers),
    }
