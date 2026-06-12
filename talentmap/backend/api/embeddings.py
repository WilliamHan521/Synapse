import logging
from fastapi import APIRouter, BackgroundTasks
from services.backfill_service import full_backfill

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/embeddings", tags=["embeddings"])


@router.post("/backfill")
async def trigger_backfill(background_tasks: BackgroundTasks):
    background_tasks.add_task(_run_backfill)
    return {"status": "running", "message": "全量向量化任务已启动"}


async def _run_backfill():
    try:
        result = await full_backfill()
        logger.info(f"Backfill completed: {result}")
    except Exception as e:
        logger.error(f"Backfill failed: {e}")
