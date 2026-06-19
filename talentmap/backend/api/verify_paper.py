import json
import logging
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import select, text
from models.base import async_session
from models.database import Author, Paper, AuthorPaper
from services.paper_verifier import verify_paper_candidate
from services.backfill_service import _build_papers_summary

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/paper", tags=["paper-verify"])


class PaperVerifyOneRequest(BaseModel):
    author_id: str
    target_company: str = ""
    target_role: str = ""
    jd: str = ""


@router.post("/verify-one")
async def verify_paper_one(req: PaperVerifyOneRequest):
    async with async_session() as session:
        result = await session.execute(
            select(Author).where(Author.id == req.author_id)
        )
        author = result.scalar_one_or_none()
        if not author:
            raise HTTPException(status_code=404, detail="Author not found")

        existing_tags = getattr(author, "skill_tags", None)
        result = await verify_paper_candidate(
            session, author,
            target_company=req.target_company,
            target_role=req.target_role,
            jd=req.jd,
            existing_tags=existing_tags,
        )

        if result.get("verified") is not None:
            await session.execute(
                text("""
                    UPDATE authors SET
                        llm_verified = :v,
                        llm_score = :s,
                        llm_evaluation = :e,
                        llm_match_reason = :m,
                        skill_tags = CAST(:t AS json),
                        verified_at = :now
                    WHERE id = :id
                """),
                {
                    "v": result["verified"],
                    "s": result.get("score"),
                    "e": result.get("evaluation", ""),
                    "m": result.get("match_reason", ""),
                    "t": json.dumps({
                        "cn": result.get("cn_tags", []),
                        "en": result.get("en_tags", []),
                    }),
                    "now": datetime.now(timezone.utc),
                    "id": req.author_id,
                },
            )
            try:
                papers_result = await session.execute(
                    select(Paper).join(AuthorPaper).where(AuthorPaper.author_id == author.id)
                    .order_by(Paper.citation_count.desc())
                )
                papers_list = [
                    {"title": p.title, "year": p.year, "venue": p.venue, "abstract": p.abstract}
                    for p in papers_result.scalars().all()
                ]
                new_summary = _build_papers_summary(
                    name=author.name or "",
                    keywords=author.keywords or [],
                    institution=(author.affiliations[0] if author.affiliations else ""),
                    inferred_company="",
                    papers=papers_list,
                    sub_category="",
                    llm_match_reason=result.get("match_reason") or "",
                    llm_evaluation=result.get("evaluation") or "",
                    skill_tags={"cn": result.get("cn_tags", [])[:10], "en": result.get("en_tags", [])[:10]},
                )[:8000]
                async with session.begin_nested():
                    await session.execute(
                        text("""
                            INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text)
                            VALUES (:id, 'papers', :sid, :email, :name, :s)
                            ON CONFLICT (source_type, source_id) DO UPDATE
                            SET summary_text = EXCLUDED.summary_text, updated_at = NOW()
                        """),
                        {
                            "id": uuid4(),
                            "sid": author.id,
                            "email": author.email or "",
                            "name": author.name or "",
                            "s": new_summary,
                        },
                    )
            except Exception as se:
                logger.warning(f"  {author.name}: failed to sync summary_text - {se}")
            await session.commit()

        return result


class PaperVerifyBatchRequest(BaseModel):
    author_ids: list[str]
    target_company: str = ""
    target_role: str = ""
    jd: str = ""


@router.post("/verify")
async def verify_paper_batch(req: PaperVerifyBatchRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_verify_batch,
        req.author_ids, req.target_company, req.target_role, req.jd,
    )
    return {"status": "running", "total": len(req.author_ids)}


async def _process_verify_batch(
    author_ids: list[str],
    target_company: str,
    target_role: str,
    jd: str,
):
    async with async_session() as session:
        for aid in author_ids:
            try:
                result = await session.execute(
                    select(Author).where(Author.id == aid)
                )
                author = result.scalar_one_or_none()
                if not author:
                    continue
                existing_tags = getattr(author, "skill_tags", None)
                vr = await verify_paper_candidate(
                    session, author,
                    target_company=target_company,
                    target_role=target_role,
                    jd=jd,
                    existing_tags=existing_tags,
                )
                if vr.get("verified") is not None:
                    await session.execute(
                        text("""
                            UPDATE authors SET
                                llm_verified = :v,
                                llm_score = :s,
                                llm_evaluation = :e,
                                llm_match_reason = :m,
                                skill_tags = CAST(:t AS json),
                                verified_at = :now
                            WHERE id = :id
                        """),
                        {
                            "v": vr["verified"],
                            "s": vr.get("score"),
                            "e": vr.get("evaluation", ""),
                            "m": vr.get("match_reason", ""),
                            "t": json.dumps({
                                "cn": vr.get("cn_tags", []),
                                "en": vr.get("en_tags", []),
                            }),
                            "now": datetime.now(timezone.utc),
                            "id": aid,
                        },
                    )
                    try:
                        papers_result = await session.execute(
                            select(Paper).join(AuthorPaper).where(AuthorPaper.author_id == author.id)
                            .order_by(Paper.citation_count.desc())
                        )
                        papers_list = [
                            {"title": p.title, "year": p.year, "venue": p.venue, "abstract": p.abstract}
                            for p in papers_result.scalars().all()
                        ]
                        new_summary = _build_papers_summary(
                            name=author.name or "",
                            keywords=author.keywords or [],
                            institution=(author.affiliations[0] if author.affiliations else ""),
                            inferred_company="",
                            papers=papers_list,
                            sub_category="",
                            llm_match_reason=vr.get("match_reason") or "",
                            llm_evaluation=vr.get("evaluation") or "",
                            skill_tags={"cn": vr.get("cn_tags", [])[:10], "en": vr.get("en_tags", [])[:10]},
                        )[:8000]
                        async with session.begin_nested():
                            await session.execute(
                                text("""
                                    INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text)
                                    VALUES (:id, 'papers', :sid, :email, :name, :s)
                                    ON CONFLICT (source_type, source_id) DO UPDATE
                                    SET summary_text = EXCLUDED.summary_text, updated_at = NOW()
                                """),
                                {
                                    "id": uuid4(),
                                    "sid": author.id,
                                    "email": author.email or "",
                                    "name": author.name or "",
                                    "s": new_summary,
                                },
                            )
                    except Exception as se:
                        logger.warning(f"  {author.name}: failed to sync summary_text - {se}")
                await session.commit()
            except Exception as e:
                logger.error(f"Batch verify failed for {aid}: {e}")
                await session.rollback()
