import logging
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from models.base import async_session
from models.database import JobPreset

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/job-presets", tags=["job_presets"])


class PresetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    company: str = Field(..., min_length=1, max_length=200)
    role: str = Field(..., min_length=1, max_length=200)
    jd: str = ""


class PresetUpdate(BaseModel):
    name: Optional[str] = None
    company: Optional[str] = None
    role: Optional[str] = None
    jd: Optional[str] = None


@router.get("")
async def list_presets():
    async with async_session() as session:
        result = await session.execute(select(JobPreset).order_by(JobPreset.updated_at.desc()))
        presets = result.scalars().all()
        return [
            {
                "id": str(p.id),
                "name": p.name,
                "company": p.company,
                "role": p.role,
                "jd": p.jd,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in presets
        ]


@router.post("", status_code=201)
async def create_preset(req: PresetCreate):
    async with async_session() as session:
        preset = JobPreset(name=req.name, company=req.company, role=req.role, jd=req.jd)
        session.add(preset)
        await session.commit()
        return {"id": str(preset.id), "name": preset.name}


@router.put("/{preset_id}")
async def update_preset(preset_id: str, req: PresetUpdate):
    from uuid import UUID
    uid = UUID(preset_id)
    async with async_session() as session:
        result = await session.execute(select(JobPreset).where(JobPreset.id == uid))
        preset = result.scalar_one_or_none()
        if not preset:
            raise HTTPException(404, "Preset not found")
        if req.name is not None:
            preset.name = req.name
        if req.company is not None:
            preset.company = req.company
        if req.role is not None:
            preset.role = req.role
        if req.jd is not None:
            preset.jd = req.jd
        preset.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        await session.commit()
        return {"id": str(preset.id), "name": preset.name}


@router.delete("")
async def delete_all_presets():
    async with async_session() as session:
        await session.execute(delete(JobPreset))
        await session.commit()
    return {"status": "deleted"}


@router.delete("/{preset_id}")
async def delete_preset(preset_id: str):
    from uuid import UUID
    uid = UUID(preset_id)
    async with async_session() as session:
        result = await session.execute(select(JobPreset).where(JobPreset.id == uid))
        preset = result.scalar_one_or_none()
        if not preset:
            raise HTTPException(404, "Preset not found")
        await session.delete(preset)
        await session.commit()
        return {"status": "deleted"}
