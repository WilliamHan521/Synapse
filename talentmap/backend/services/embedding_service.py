import logging
from datetime import datetime, timezone
from openai import AsyncOpenAI
from sqlalchemy import text
from config import settings
from models.base import engine

logger = logging.getLogger(__name__)

_client = AsyncOpenAI(
    api_key=settings.dashscope_api_key,
    base_url=settings.embedding_base_url
)


def _parse_vector(val):
    """pgvector returns STRING via raw text() SQL, but list[float] via ORM. Handle both."""
    if isinstance(val, str):
        return [float(x) for x in val.strip("[]").split(",")]
    return list(val)


async def embed_text_cached(query_text: str) -> tuple[list[float], bool]:
    """Check query_embedding_cache first, call API if not found. Returns (vector, was_cached)."""
    try:
        async with engine.begin() as conn:
            row = (await conn.execute(
                text("SELECT embedding FROM query_embedding_cache WHERE query_text = :q"),
                {"q": query_text},
            )).fetchone()
            if row:
                vec = _parse_vector(row[0])
                await conn.execute(
                    text("UPDATE query_embedding_cache SET hit_count = hit_count + 1, last_used_at = :now WHERE query_text = :q"),
                    {"q": query_text, "now": datetime.now(timezone.utc)},
                )
                return vec, True
    except Exception as e:
        logger.warning(f"Cache read failed: {e}")

    vec = await embed_text(query_text)

    vec_str = "[" + ",".join(str(v) for v in vec) + "]"
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(f"""
                    INSERT INTO query_embedding_cache (query_text, embedding, hit_count, created_at, last_used_at)
                    VALUES (:q, '{vec_str}'::vector, 1, :now, :now)
                    ON CONFLICT (query_text) DO NOTHING
                """),
                {"q": query_text, "now": datetime.now(timezone.utc)},
            )
    except Exception as e:
        logger.error(f"Cache write failed: {e}")
    return vec, False


async def embed_text(text: str) -> list[float]:
    truncated = text[:8000] if len(text) > 8000 else text
    try:
        response = await _client.embeddings.create(
            model=settings.embedding_model,
            input=truncated,
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Embedding API call failed [{type(e).__name__}]: {e}")
        raise


async def embed_batch(texts: list[str]) -> list[list[float]]:
    truncated = [t[:8000] if len(t) > 8000 else t for t in texts]
    response = await _client.embeddings.create(
        model=settings.embedding_model,
        input=truncated,
    )
    return [d.embedding for d in response.data]
