import json
import re
import logging
from uuid import UUID
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import select, and_, delete
from models.base import async_session
from models.database import KeywordConversionRecord
from services.llm_service import generate_search_keywords

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/keywords", tags=["keywords"])


class KeywordGenerateInput(BaseModel):
    keyword: str
    company_name: Optional[str] = ""
    job_title: Optional[str] = ""
    job_jd: Optional[str] = ""
    additional_info: Optional[str] = ""


class KeywordGenerateOutput(BaseModel):
    general_keywords: list[str]
    github_keywords: list[str]
    s2_keywords: list[str]
    competitor_companies: list[str]


class KeywordSaveInput(BaseModel):
    user_id: str = "admin"
    record_name: str
    keyword: str
    company_name: Optional[str] = ""
    job_title: Optional[str] = ""
    job_jd: Optional[str] = ""
    additional_info: Optional[str] = ""
    general_keywords: list[str]
    github_keywords: list[str]
    s2_keywords: list[str]
    competitor_companies: list[str]


class KeywordSaveOutput(BaseModel):
    id: str
    record_name: str
    created_at: str


class KeywordHistoryItem(BaseModel):
    id: str
    record_name: str
    keyword: str
    company_name: Optional[str] = ""
    created_at: str


class KeywordHistoryDetail(BaseModel):
    id: str
    user_id: str
    record_name: str
    keyword: str
    company_name: Optional[str] = ""
    job_title: Optional[str] = ""
    job_jd: Optional[str] = ""
    additional_info: Optional[str] = ""
    general_keywords: list[str]
    github_keywords: list[str]
    s2_keywords: list[str]
    competitor_companies: list[str]
    created_at: str


@router.post("/generate")
async def generate_keywords(input_data: KeywordGenerateInput) -> KeywordGenerateOutput:
    llm_response = await generate_search_keywords(
        keyword=input_data.keyword,
        company_name=input_data.company_name or "",
        job_title=input_data.job_title or "",
        job_jd=input_data.job_jd or "",
        additional_info=input_data.additional_info or "",
    )
    if not llm_response:
        raise HTTPException(status_code=500, detail="LLM 返回空响应")
    m = re.search(r'\{.*\}', llm_response, re.DOTALL)
    if not m:
        logger.error(f"LLM 返回无 JSON (raw): {llm_response[:300]}")
        raise HTTPException(status_code=500, detail="LLM 返回无 JSON 结构")
    cleaned = m.group(0)
    cleaned = re.sub(r'^```json\s*', '', cleaned)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        logger.error(f"LLM 返回非 JSON (raw): {llm_response[:300]}")
        logger.error(f"LLM 返回非 JSON (cleaned): {cleaned[:300]}")
        raise HTTPException(status_code=500, detail="LLM 返回格式异常，无法解析为 JSON")
    return KeywordGenerateOutput(
        general_keywords=parsed.get("general_keywords", []),
        github_keywords=parsed.get("github_keywords", []),
        s2_keywords=parsed.get("s2_keywords", []),
        competitor_companies=parsed.get("competitor_companies", []),
    )


@router.post("/save")
async def save_keywords(input_data: KeywordSaveInput) -> KeywordSaveOutput:
    async with async_session() as session:
        existing = await session.execute(
            select(KeywordConversionRecord).where(
                and_(
                    KeywordConversionRecord.user_id == input_data.user_id,
                    KeywordConversionRecord.record_name == input_data.record_name,
                )
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=409,
                detail=f"记录名称「{input_data.record_name}」已存在，请修改",
            )
        record = KeywordConversionRecord(
            user_id=input_data.user_id,
            record_name=input_data.record_name,
            keyword=input_data.keyword,
            company_name=input_data.company_name or None,
            job_title=input_data.job_title or None,
            job_jd=input_data.job_jd or None,
            additional_info=input_data.additional_info or None,
            general_keywords=input_data.general_keywords,
            github_keywords=input_data.github_keywords,
            s2_keywords=input_data.s2_keywords,
            competitor_companies=input_data.competitor_companies,
        )
        session.add(record)
        await session.commit()
        return KeywordSaveOutput(
            id=str(record.id),
            record_name=record.record_name,
            created_at=record.created_at.isoformat() if record.created_at else "",
        )


@router.get("/history")
async def list_history(user_id: str = "admin") -> list[KeywordHistoryItem]:
    async with async_session() as session:
        result = await session.execute(
            select(KeywordConversionRecord)
            .where(
                KeywordConversionRecord.user_id == user_id,
                KeywordConversionRecord.record_name.isnot(None),
            )
            .order_by(KeywordConversionRecord.created_at.desc())
        )
        records = result.scalars().all()
        return [
            KeywordHistoryItem(
                id=str(r.id),
                record_name=r.record_name,
                keyword=r.keyword,
                company_name=r.company_name or "",
                created_at=r.created_at.isoformat() if r.created_at else "",
            )
            for r in records
        ]


@router.delete("/history/{record_id}")
async def delete_keyword_history(record_id: str):
    try:
        uid = UUID(record_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的 ID 格式")
    async with async_session() as session:
        result = await session.execute(
            select(KeywordConversionRecord).where(KeywordConversionRecord.id == uid)
        )
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")
        await session.delete(record)
        await session.commit()
    return {"status": "deleted"}


@router.delete("/history")
async def delete_all_keyword_history(user_id: str = "admin"):
    async with async_session() as session:
        await session.execute(
            delete(KeywordConversionRecord).where(
                KeywordConversionRecord.user_id == user_id
            )
        )
        await session.commit()
    return {"status": "deleted"}


@router.get("/history/{record_id}")
async def get_history_detail(record_id: str) -> KeywordHistoryDetail:
    try:
        uid = UUID(record_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的 ID 格式")
    async with async_session() as session:
        result = await session.execute(
            select(KeywordConversionRecord).where(KeywordConversionRecord.id == uid)
        )
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")
        return KeywordHistoryDetail(
            id=str(record.id),
            user_id=record.user_id,
            record_name=record.record_name,
            keyword=record.keyword,
            company_name=record.company_name or "",
            job_title=record.job_title or "",
            job_jd=record.job_jd or "",
            additional_info=record.additional_info or "",
            general_keywords=record.general_keywords or [],
            github_keywords=record.github_keywords or [],
            s2_keywords=record.s2_keywords or [],
            competitor_companies=record.competitor_companies or [],
            created_at=record.created_at.isoformat() if record.created_at else "",
        )
