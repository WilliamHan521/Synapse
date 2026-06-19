import json
import logging
from typing import Optional
from uuid import UUID, uuid4
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session
from services.github_verifier import verify_candidate
from services.backfill_service import _build_github_summary

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/github", tags=["github_verify"])


class VerifyRequest(BaseModel):
    candidate_ids: list[str] = Field(..., min_length=1, max_length=100)
    target_company: str = Field(default="")
    target_role: str = Field(default="")
    jd: str = Field(default="")
    re_verify: bool = Field(default=False)
    browser: bool = Field(default=False)


async def _process_verify_batch(candidate_ids: list[str], target_company: str, target_role: str, jd: str, re_verify: bool, browser: bool):
    logger.info(f"Starting LLM verify batch for {target_company}/{target_role} ({len(candidate_ids)} candidates, re_verify={re_verify})")
    verified_count = 0
    failed_count = 0

    async with async_session() as session:
        all_rows = []
        for cid in candidate_ids:
            row = await session.execute(
                text("SELECT * FROM github_authors WHERE id = :id"),
                {"id": UUID(cid)},
            )
            row_data = row.one_or_none()
            if row_data:
                all_rows.append(row_data)

        logger.info(f"Found {len(all_rows)} candidates to verify")

        for row in all_rows:
            candidate = dict(row._mapping)
            try:
                existing = candidate.get("skill_tags") or {}
                result = await verify_candidate(candidate, target_company=target_company, target_role=target_role, jd=jd, browser=browser, existing_tags=existing)
                cn = result.get("cn_tags", [])
                en = result.get("en_tags", [])
                skill_tags = {"cn": cn[:10], "en": en[:10]}
                async with session.begin_nested():
                    await session.execute(
                        text("UPDATE github_authors SET llm_verified = :v, llm_score = :sc, llm_evaluation = :e, llm_match_reason = :mr, skill_tags = :st, verified_at = NOW(), last_updated = NOW() WHERE id = :id"),
                        {"v": result.get("verified"), "sc": result.get("score"), "e": result.get("evaluation"), "mr": result.get("match_reason"), "st": json.dumps(skill_tags), "id": candidate["id"]},
                    )
                try:
                    new_summary = _build_github_summary(
                        candidate.get("name", ""),
                        candidate.get("company", ""),
                        candidate.get("bio", ""),
                        candidate.get("location", ""),
                        candidate.get("repos", {}),
                        candidate.get("commit_count", 0),
                        result.get("match_reason") or "",
                        candidate.get("sub_category") or "",
                        result.get("evaluation") or "",
                        skill_tags,
                    )[:8000]
                    async with session.begin_nested():
                        await session.execute(
                            text("""
                                INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text)
                                VALUES (:id, 'github', :sid, :email, :name, :s)
                                ON CONFLICT (source_type, source_id) DO UPDATE
                                SET summary_text = EXCLUDED.summary_text, updated_at = NOW()
                            """),
                            {
                                "id": uuid4(),
                                "sid": candidate["id"],
                                "email": candidate.get("email", ""),
                                "name": candidate.get("name", ""),
                                "s": new_summary,
                            },
                        )
                except Exception as se:
                    logger.warning(f"  {candidate.get('name', '')}: failed to sync summary_text - {se}")
                if result.get("verified") is not None:
                    verified_count += 1
                else:
                    failed_count += 1
                logger.info(f"  {candidate.get('name', '')}: verified={result.get('verified')}, score={result.get('score')}")
            except Exception as e:
                logger.error(f"  {candidate.get('name', '')}: failed - {e}")
                failed_count += 1

        await session.commit()

    logger.info(f"Verify batch complete: {verified_count} done, {failed_count} failed")


@router.post("/verify")
async def trigger_verify(req: VerifyRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_verify_batch,
        req.candidate_ids, req.target_company, req.target_role, req.jd, req.re_verify, req.browser,
    )
    return {
        "status": "running",
        "message": f"开始验证 {len(req.candidate_ids)} 位候选人（{req.target_company}/{req.target_role}）",
    }


class VerifyOneRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    target_company: str = Field(default="")
    target_role: str = Field(default="")
    jd: str = Field(default="")


@router.post("/verify-one")
async def verify_one_sync(req: VerifyOneRequest):
    """同步验证单个候选人，等待 LLM 完成后直接返回结果"""
    logger.info(f"→ verify-one called: company={req.target_company!r}, role={req.target_role!r}, jd={req.jd!r}")
    uid = UUID(req.candidate_id)
    async with async_session() as session:
        row = await session.execute(
            text("SELECT * FROM github_authors WHERE id = :id"),
            {"id": uid},
        )
        row_data = row.one_or_none()
        if not row_data:
            raise HTTPException(404, "Candidate not found")
        candidate = dict(row_data._mapping)

    # 查询个人仓库和贡献仓库
    own_repos = []
    contrib_repos = []
    async with async_session() as qsession:
        own_rows = await qsession.execute(text("""
            SELECT gr.*, gar.recent_commits, gar.commit_count
            FROM github_author_repos gar
            JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
            WHERE gar.author_id = :aid AND gar.is_own = TRUE
            ORDER BY gr.stars DESC
        """), {"aid": uid})
        own_repos = [dict(r._mapping) for r in own_rows.all()]

        contrib_rows = await qsession.execute(text("""
            SELECT gr.*, gar.recent_commits, gar.commit_count
            FROM github_author_repos gar
            JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
            WHERE gar.author_id = :aid AND gar.is_own = FALSE
            ORDER BY gr.stars DESC
        """), {"aid": uid})
        contrib_repos = [dict(r._mapping) for r in contrib_rows.all()]

    existing = candidate.get("skill_tags") or {}
    result = await verify_candidate(candidate, target_company=req.target_company, target_role=req.target_role, jd=req.jd, existing_tags=existing, own_repos=own_repos, contrib_repos=contrib_repos)
    cn = result.get("cn_tags", [])
    en = result.get("en_tags", [])
    skill_tags = {"cn": cn[:10], "en": en[:10]}
    async with async_session() as session:
        await session.execute(
            text("UPDATE github_authors SET llm_verified = :v, llm_score = :sc, llm_evaluation = :e, llm_match_reason = :mr, skill_tags = :st, verified_at = NOW(), last_updated = NOW() WHERE id = :id"),
            {"v": result.get("verified"), "sc": result.get("score"), "e": result.get("evaluation"), "mr": result.get("match_reason"), "st": json.dumps(skill_tags), "id": uid},
        )
        try:
            new_summary = _build_github_summary(
                candidate.get("name", ""),
                candidate.get("company", ""),
                candidate.get("bio", ""),
                candidate.get("location", ""),
                candidate.get("repos", {}),
                candidate.get("commit_count", 0),
                result.get("match_reason") or "",
                candidate.get("sub_category") or "",
                result.get("evaluation") or "",
                skill_tags,
            )[:8000]
            async with session.begin_nested():
                await session.execute(
                    text("""
                        INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text)
                        VALUES (:id, 'github', :sid, :email, :name, :s)
                        ON CONFLICT (source_type, source_id) DO UPDATE
                        SET summary_text = EXCLUDED.summary_text, updated_at = NOW()
                    """),
                    {
                        "id": uuid4(),
                        "sid": uid,
                        "email": candidate.get("email", ""),
                        "name": candidate.get("name", ""),
                        "s": new_summary,
                    },
                )
        except Exception as se:
            logger.warning(f"  {candidate.get('name', '')}: failed to sync summary_text - {se}")
        await session.commit()

    return result
