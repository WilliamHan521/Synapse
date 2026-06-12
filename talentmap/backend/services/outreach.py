import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import OutreachRecord


async def create_outreach_record(
    session: AsyncSession,
    batch_id: uuid.UUID,
    author_id: uuid.UUID,
    candidate_name: str,
    candidate_email: str,
    candidate_affiliation: str,
    candidate_topics: list[str],
    papers_used: list[dict],
    outreach_subject: str,
    outreach_body: str,
    target_company: str,
    target_role: str,
    status: str = "draft",
    job_id: Optional[uuid.UUID] = None,
) -> OutreachRecord:
    record = OutreachRecord(
        id=uuid.uuid4(),
        batch_id=batch_id,
        job_id=job_id,
        author_id=author_id,
        candidate_name=candidate_name,
        candidate_email=candidate_email,
        candidate_affiliation=candidate_affiliation,
        candidate_topics=candidate_topics,
        papers_used=papers_used,
        outreach_subject=outreach_subject,
        outreach_body=outreach_body,
        target_company=target_company,
        target_role=target_role,
        sent_at=datetime.now(timezone.utc),
        status=status,
    )
    session.add(record)
    return record


async def create_send_job(session: AsyncSession, company: str, role: str, jd: str = "") -> uuid.UUID:
    from models.database import SendJob
    result = await session.execute(
        select(SendJob).where(SendJob.company == company, SendJob.role == role)
    )
    existing = result.scalar_one_or_none()
    if existing:
        existing.jd = jd or existing.jd
        existing.updated_at = datetime.now(timezone.utc)
        return existing.id
    job = SendJob(id=uuid.uuid4(), company=company, role=role, jd=jd)
    session.add(job)
    return job.id


async def list_send_jobs(session: AsyncSession) -> list[dict]:
    from models.database import SendJob
    result = await session.execute(
        select(SendJob).order_by(SendJob.updated_at.desc())
    )
    jobs = result.scalars().all()
    output = []
    for job in jobs:
        count_result = await session.execute(
            select(OutreachRecord).where(OutreachRecord.job_id == job.id)
        )
        total_sent = len(count_result.all())
        output.append({
            "id": str(job.id),
            "company": job.company,
            "role": job.role,
            "jd": job.jd,
            "total_sent": total_sent,
            "created_at": job.created_at.isoformat() if job.created_at else "",
        })
    return output


async def get_draft_by_author(session: AsyncSession, author_id: str) -> Optional[OutreachRecord]:
    result = await session.execute(
        select(OutreachRecord)
        .where(OutreachRecord.author_id == author_id, OutreachRecord.status == "draft")
        .order_by(OutreachRecord.sent_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_draft_by_id(session: AsyncSession, record_id: str) -> Optional[OutreachRecord]:
    from sqlalchemy import text
    result = await session.execute(
        select(OutreachRecord).where(OutreachRecord.id == record_id)
    )
    return result.scalar_one_or_none()


async def update_draft(
    session: AsyncSession,
    record_id: uuid.UUID,
    subject: str,
    body: str,
) -> Optional[OutreachRecord]:
    result = await session.execute(
        select(OutreachRecord).where(OutreachRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if record:
        record.outreach_subject = subject
        record.outreach_body = body
    return record
