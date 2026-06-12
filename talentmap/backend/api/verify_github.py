import logging
from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session
from services.github_verifier import verify_candidate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/github", tags=["github_verify"])


class VerifyRequest(BaseModel):
    sub_category: str = Field(..., min_length=1)
    max_people: int = Field(default=20, ge=1, le=500)
    candidate_ids: Optional[list[str]] = None
    re_verify: bool = Field(default=False)
    browser: bool = Field(default=False)


async def _process_verify_batch(sub_category: str, max_people: int, candidate_ids: Optional[list[str]], re_verify: bool, browser: bool):
    logger.info(f"Starting LLM verify batch for {sub_category} (max={max_people}, re_verify={re_verify})")
    verified_count = 0
    failed_count = 0

    async with async_session() as session:
        if candidate_ids:
            rows = await session.execute(
                text("SELECT * FROM github_authors WHERE id = ANY(:ids)"),
                {"ids": candidate_ids},
            )
        else:
            verified_cond = "llm_verified IS NULL OR llm_verified = FALSE" if re_verify else "llm_verified IS NULL"
            rows = await session.execute(
                text(f"SELECT * FROM github_authors WHERE sub_category = :sc AND ({verified_cond}) ORDER BY last_updated ASC NULLS FIRST LIMIT :lim"),
                {"sc": sub_category, "lim": max_people},
            )

        all_rows = rows.all()
        logger.info(f"Found {len(all_rows)} candidates to verify")

        for row in all_rows:
            candidate = dict(row._mapping)
            try:
                result = await verify_candidate(candidate, sub_category, browser=browser)
                async with session.begin_nested():
                        await session.execute(
                            text("UPDATE github_authors SET llm_verified = :v, llm_evaluation = :e, llm_match_reason = :mr, verified_at = NOW(), last_updated = NOW() WHERE id = :id"),
                        {"v": result.get("verified"), "e": result.get("evaluation"), "mr": result.get("match_reason"), "id": candidate["id"]},
                    )
                if result.get("verified") is not None:
                    verified_count += 1
                else:
                    failed_count += 1
                logger.info(f"  {candidate.get('name', '')}: verified={result.get('verified')}")
            except Exception as e:
                logger.error(f"  {candidate.get('name', '')}: failed - {e}")
                failed_count += 1

        await session.commit()
    logger.info(f"Verify batch complete: {verified_count} done, {failed_count} failed")


@router.post("/verify")
async def trigger_verify(req: VerifyRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_verify_batch,
        req.sub_category, req.max_people, req.candidate_ids, req.re_verify, req.browser,
    )
    return {
        "status": "running",
        "message": f"开始验证 {req.max_people} 位候选人（{req.sub_category}）",
    }
