import asyncio
import uuid
import logging
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text as sa_text
from models.base import async_session
from models.database import Author, OutreachRecord
from services.llm_service import generate_outreach_letter, generate_github_outreach_letter
from services.smtp_service import send_email
from services.outreach import create_outreach_record, create_send_job, list_send_jobs, get_draft_by_author, get_draft_by_id, update_draft
from services.embedding_service import embed_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/outreach", tags=["outreach"])

_task_store: dict[str, dict] = {}


class SendRequest(BaseModel):
    candidate_ids: list[str] = Field(..., min_length=1, max_length=100)
    target_company: str = Field(..., min_length=1)
    target_role: str = Field(..., min_length=1)
    jd: str = ""
    requirements: str = ""
    user_email: str
    user_name: str = "Recruiter"
    job_id: Optional[str] = None
    source: str = Field(default="papers", pattern="^(papers|github)$")


class GenerateRequest(BaseModel):
    candidate_ids: list[str] = Field(..., min_length=1, max_length=100)
    target_company: str = Field(..., min_length=1)
    target_role: str = Field(..., min_length=1)
    jd: str = ""
    requirements: str = ""
    job_id: Optional[str] = None
    source: str = Field(default="papers", pattern="^(papers|github)$")


class JobCreateRequest(BaseModel):
    company: str = Field(..., min_length=1)
    role: str = Field(..., min_length=1)
    jd: str = ""


class UpdateDraftRequest(BaseModel):
    subject: str
    body: str


async def _get_author_info(session, author_id: str, target_role: str):
    from models.database import Paper, AuthorPaper, Institution
    result = await session.execute(select(Author).where(Author.id == author_id))
    author = result.scalar_one_or_none()
    if not author:
        return None

    affiliation = ""
    if author.institution_id:
        inst_result = await session.execute(
            select(Institution).where(Institution.id == author.institution_id)
        )
        inst = inst_result.scalar_one_or_none()
        if inst:
            affiliation = inst.name

    papers = await _select_top_papers(session, author_id, target_role)

    first_author_count = 0
    if papers:
        count_result = await session.execute(
            sa_text("SELECT count(*) FROM author_papers WHERE author_id = :aid AND author_order = 1"),
            {"aid": author_id},
        )
        first_author_count = count_result.scalar() or 0

    return {
        "author": author,
        "affiliation": affiliation,
        "papers": papers,
        "first_author_count": first_author_count,
    }


async def _select_top_papers(session, author_id: str, target_role: str, limit: int = 3) -> list:
    from models.database import Paper as PaperModel, AuthorPaper
    try:
        role_embedding = await embed_text(target_role)
        vec_str = "[" + ",".join(str(v) for v in role_embedding) + "]"
        sql = sa_text(f"""
            SELECT p.id, p.title, p.abstract, p.venue, p.year, p.citation_count, p.url
            FROM papers p
            JOIN author_papers ap ON p.id = ap.paper_id
            WHERE ap.author_id = :author_id AND p.embedding IS NOT NULL
            ORDER BY p.embedding <=> '{vec_str}'::vector
            LIMIT :limit
        """)
        result = await session.execute(sql, {"author_id": author_id, "limit": limit})
        papers = [dict(row._mapping) for row in result.all()]
        if papers:
            return papers
    except Exception:
        pass

    sql = sa_text("""
        SELECT p.id, p.title, p.abstract, p.venue, p.year, p.citation_count, p.url
        FROM papers p
        JOIN author_papers ap ON p.id = ap.paper_id
        WHERE ap.author_id = :author_id
        ORDER BY p.citation_count DESC
        LIMIT :limit
    """)
    result = await session.execute(sql, {"author_id": author_id, "limit": limit})
    return [dict(row._mapping) for row in result.all()]


def _parse_letter(letter: str) -> tuple[str, str]:
    letter = letter.strip()
    if not letter:
        return "邀请交流", ""
    import re
    m_title = re.search(r'\*{0,2}邮件标题\*{0,2}[：:]\s*(.+?)[\n\r]', letter)
    if m_title:
        subject = m_title.group(1).strip()
    else:
        for line in letter.split("\n"):
            if line.startswith("Subject:"):
                subject = line.replace("Subject:", "").strip()
                break
        else:
            subject = "邀请交流"
    m_body = re.search(r'\*{0,2}邮件正文\*{0,2}[：:]\s*', letter)
    if m_body:
        body = letter[m_body.end():].strip()
    else:
        lines = letter.split("\n")
        body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
    return subject, body


def _papers_to_used(papers: list) -> list:
    return [
        {"title": p["title"], "venue": p["venue"], "year": p["year"],
         "citation_count": p["citation_count"], "url": p.get("url")}
        for p in papers
    ]


async def _get_github_author_info(session, author_id: str):
    from models.database import GithubAuthor
    from sqlalchemy import select
    result = await session.execute(select(GithubAuthor).where(GithubAuthor.id == author_id))
    author = result.scalar_one_or_none()
    if not author:
        return None
    repos_list = []
    if author.repos:
        for name, info in author.repos.items():
            repos_list.append({
                "name": name,
                "description": info.get("description", ""),
                "stars": info.get("stars", 0),
                "html_url": info.get("html_url", ""),
            })
    return {
        "author": author,
        "repos": repos_list,
    }


# --- job management ---

@router.post("/jobs")
async def create_job(req: JobCreateRequest):
    async with async_session() as session:
        job_id = await create_send_job(session, req.company, req.role, req.jd)
        await session.commit()
    return {"id": str(job_id), "company": req.company, "role": req.role, "jd": req.jd}


@router.get("/jobs")
async def get_jobs():
    async with async_session() as session:
        return await list_send_jobs(session)


# --- generate drafts (preview) ---

@router.post("/generate")
async def generate_drafts(req: GenerateRequest):
    batch_id = uuid.uuid4()
    job_uuid = uuid.UUID(req.job_id) if req.job_id else None
    sem = asyncio.Semaphore(5)
    results: list[dict] = []
    total = len(req.candidate_ids)
    done = 0

    async def _gen_one(cid: str, idx: int):
        nonlocal done
        async with sem:
            async with async_session() as session:
                try:
                    if req.source == "github":
                        info = await _get_github_author_info(session, cid)
                        if not info:
                            done += 1
                            logger.warning(f"  [{idx}/{total}] GitHub 作者不存在: {cid[:8]}")
                            return
                        author = info["author"]
                        logger.info(f"  [{idx}/{total}] 生成邮件: {author.name} (github)")
                        existing = await get_draft_by_author(session, cid)
                        if existing:
                            await session.delete(existing)
                            await session.commit()
                        letter = await generate_github_outreach_letter(
                            candidate_name=author.name,
                            github_username=author.github_username or "",
                            company=author.company or "",
                            repos=info["repos"],
                            location=author.location or "",
                            bio=author.bio or "",
                            commit_count=author.commit_count or 0,
                            llm_match_reason=author.llm_match_reason or "",
                            target_company=req.target_company, target_role=req.target_role, jd=req.jd,
                        )
                        subject, body = _parse_letter(letter)
                        record = await create_outreach_record(
                            session=session, batch_id=batch_id, author_id=None,
                            candidate_name=author.name, candidate_email=author.email or "",
                            candidate_affiliation=author.company or "",
                            candidate_topics=[], papers_used=[],
                            outreach_subject=subject, outreach_body=body,
                            target_company=req.target_company, target_role=req.target_role,
                            status="draft", job_id=job_uuid,
                        )
                        await session.commit()
                        results.append({
                            "record_id": str(record.id), "candidate_id": cid,
                            "candidate_name": author.name, "candidate_email": author.email or "",
                            "subject": subject, "body": body, "status": "draft",
                        })
                    else:
                        info = await _get_author_info(session, cid, req.target_role)
                        if not info:
                            done += 1
                            logger.warning(f"  [{idx}/{total}] 论文作者不存在: {cid[:8]}")
                            return
                        author = info["author"]
                        logger.info(f"  [{idx}/{total}] 生成邮件: {author.name} (papers)")
                        existing = await get_draft_by_author(session, cid)
                        if existing:
                            await session.delete(existing)
                            await session.commit()
                        letter = await generate_outreach_letter(
                            candidate_name=author.name, institution=info["affiliation"],
                            papers=info["papers"],
                            keywords="、".join(author.keywords or []) or "未提供",
                            paper_count=author.paper_count or 0,
                            citation_count=author.citation_count or 0,
                            h_index=author.h_index or 0,
                            target_company=req.target_company, target_role=req.target_role, jd=req.jd or "未提供",
                        )
                        subject, body = _parse_letter(letter)
                        papers_used = _papers_to_used(info["papers"])
                        record = await create_outreach_record(
                            session=session, batch_id=batch_id, author_id=author.id,
                            candidate_name=author.name, candidate_email=author.email or "",
                            candidate_affiliation=info["affiliation"],
                            candidate_topics=author.keywords or [], papers_used=papers_used,
                            outreach_subject=subject, outreach_body=body,
                            target_company=req.target_company, target_role=req.target_role,
                            status="draft", job_id=job_uuid,
                        )
                        await session.commit()
                        results.append({
                            "record_id": str(record.id), "candidate_id": cid,
                            "candidate_name": author.name, "candidate_email": author.email or "",
                            "subject": subject, "body": body, "status": "draft",
                        })
                    done += 1
                    logger.info(f"  [{idx}/{total}] ✅ {author.name} 完成 ({done}/{total})")
                except Exception as e:
                    await session.rollback()
                    logger.error(f"  [{idx}/{total}] ❌ {cid[:8]} 失败: {type(e).__name__}: {e}")
                    done += 1

    await asyncio.gather(*[_gen_one(cid, i+1) for i, cid in enumerate(req.candidate_ids)], return_exceptions=True)
    logger.info(f"生成完成: {len(results)}/{total} 成功")
    return {"batch_id": str(batch_id), "drafts": results}


# --- update draft ---

@router.put("/drafts/{record_id}")
async def update_draft_endpoint(record_id: str, req: UpdateDraftRequest):
    rid = uuid.UUID(record_id)
    async with async_session() as session:
        record = await get_draft_by_id(session, rid)
        if not record:
            raise HTTPException(404, "Draft not found")
        await update_draft(session, rid, req.subject, req.body)
        await session.commit()
    return {"record_id": record_id, "status": "draft"}


# --- send (single or batch) ---

@router.post("/send")
async def send_outreach(req: SendRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    _task_store[task_id] = {
        "task_id": task_id, "status": "processing",
        "total": len(req.candidate_ids), "sent": 0, "failed": 0, "results": [],
    }
    background_tasks.add_task(
        _process_send_task, task_id, req.candidate_ids, req.target_company,
        req.target_role, req.jd, req.requirements, req.user_name, req.user_email, req.job_id
    )
    return _task_store[task_id]


async def _process_send_task(
    task_id: str, candidate_ids: list[str],
    target_company: str, target_role: str,
    jd: str, requirements: str, user_name: str, user_email: str,
    job_id_str: Optional[str] = None,
):
    batch_id = uuid.uuid4()
    job_uuid = uuid.UUID(job_id_str) if job_id_str else None
    sem = asyncio.Semaphore(5)
    batch_id = uuid.uuid4()
    sem = asyncio.Semaphore(5)

    async def _send_one(cid: str):
        async with sem:
            async with async_session() as session:
                info = await _get_author_info(session, cid, target_role)
                if not info:
                    _task_store[task_id]["failed"] += 1
                    return
                author = info["author"]
                if not author.email or author.email_status not in ("available", "inferred", "found"):
                    _task_store[task_id]["failed"] += 1
                    _task_store[task_id]["results"].append({
                        "candidate_id": cid, "status": "skipped", "reason": "email_missing"
                    })
                    return

                # check existing draft
                draft = await get_draft_by_author(session, cid)
                if draft:
                    subject = draft.outreach_subject or ""
                    body = draft.outreach_body or ""
                else:
                    letter = await generate_outreach_letter(
                        candidate_name=author.name, institution=info["affiliation"],
                        papers=info["papers"],
                        keywords="、".join(author.keywords or []) or "未提供",
                        paper_count=author.paper_count or 0,
                        citation_count=author.citation_count or 0,
                        h_index=author.h_index or 0,
                        target_company=target_company, target_role=target_role,
                        jd=jd or "未提供",
                    )
                    subject, body = _parse_letter(letter)

                try:
                    success = await send_email(
                        to_email=author.email, subject=subject, body=body,
                        from_name=user_name, reply_to=user_email,
                    )
                    status = "sent" if success else "failed"
                except Exception:
                    subject, body = "", ""
                    status = "failed"

                papers_used = _papers_to_used(info["papers"])
                record = await create_outreach_record(
                    session=session, batch_id=batch_id, author_id=author.id,
                    candidate_name=author.name, candidate_email=author.email or "",
                    candidate_affiliation=info["affiliation"],
                    candidate_topics=author.keywords or [], papers_used=papers_used,
                    outreach_subject=subject, outreach_body=body,
                    target_company=target_company, target_role=target_role,
                    status=status, job_id=job_uuid,
                )
                await session.commit()
                if status == "sent":
                    _task_store[task_id]["sent"] += 1
                else:
                    _task_store[task_id]["failed"] += 1
                _task_store[task_id]["results"].append({
                    "candidate_id": cid, "status": status, "subject": subject
                })

    await asyncio.gather(*[_send_one(cid) for cid in candidate_ids])
    if _task_store[task_id]["sent"] == 0 and _task_store[task_id]["failed"] > 0:
        _task_store[task_id]["status"] = "failed"
    else:
        _task_store[task_id]["status"] = "completed"


# --- task status ---

@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    task = _task_store.get(task_id)
    if not task:
        return {"task_id": task_id, "status": "not_found"}
    return task


# --- records ---

@router.get("/records")
async def get_outreach_records(page: int = 1, page_size: int = 20, status: Optional[str] = None):
    async with async_session() as session:
        query = select(OutreachRecord).order_by(OutreachRecord.sent_at.desc())
        if status:
            query = query.where(OutreachRecord.status == status)
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await session.execute(query)
        records = result.all()
        return [
            {
                "id": str(r.id), "batch_id": str(r.batch_id),
                "candidate_name": r.candidate_name, "candidate_email": r.candidate_email,
                "candidate_affiliation": r.candidate_affiliation,
                "candidate_topics": r.candidate_topics, "papers_used": r.papers_used,
                "outreach_subject": r.outreach_subject, "outreach_body": r.outreach_body,
                "target_company": r.target_company, "target_role": r.target_role,
                "sent_at": r.sent_at.isoformat() if r.sent_at else None,
                "status": r.status, "error_message": r.error_message,
            }
            for (r,) in records
        ]
