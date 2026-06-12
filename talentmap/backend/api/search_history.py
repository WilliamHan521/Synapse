import uuid
import json
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/search/history", tags=["search_history"])


class SaveHistoryRequest(BaseModel):
    user_id: str = Field(default="admin")
    record_name: str = Field(..., min_length=1)
    tab_type: str = Field(..., pattern=r"^(local|academic|github-crawl)$")
    search_params: dict


@router.post("")
async def save_history(req: SaveHistoryRequest):
    rid = str(uuid.uuid4())
    async with async_session() as session:
        await session.execute(
            text("""
                INSERT INTO search_history (id, user_id, record_name, tab_type, search_params, created_at)
                VALUES (:id, :uid, :name, :tab, :params, :now)
            """),
            {
                "id": rid,
                "uid": req.user_id,
                "name": req.record_name,
                "tab": req.tab_type,
                "params": json.dumps(req.search_params),
                "now": datetime.now(timezone.utc),
            },
        )
        await session.commit()
    return {"id": rid, "record_name": req.record_name, "created_at": datetime.now(timezone.utc).isoformat()}


@router.get("")
async def list_history(user_id: str = "admin", tab_type: Optional[str] = None):
    sql = "SELECT id, record_name, tab_type, created_at FROM search_history WHERE user_id = :uid"
    params = {"uid": user_id}
    if tab_type:
        sql += " AND tab_type = :tab"
        params["tab"] = tab_type
    sql += " ORDER BY created_at DESC LIMIT 50"

    async with async_session() as session:
        rows = (await session.execute(text(sql), params)).all()
    return [
        {
            "id": str(r[0]),
            "record_name": r[1],
            "tab_type": r[2],
            "created_at": r[3].isoformat() if r[3] else "",
        }
        for r in rows
    ]


@router.get("/{history_id}")
async def get_history_detail(history_id: str):
    async with async_session() as session:
        row = (await session.execute(
            text("SELECT id, user_id, record_name, tab_type, search_params, created_at FROM search_history WHERE id = :id"),
            {"id": history_id},
        )).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="History not found")
    return {
        "id": str(row[0]),
        "user_id": row[1],
        "record_name": row[2],
        "tab_type": row[3],
        "search_params": row[4] if isinstance(row[4], dict) else {},
        "created_at": row[5].isoformat() if row[5] else "",
    }


@router.delete("")
async def delete_all_history(tab_type: str = ""):
    async with async_session() as session:
        sql = "DELETE FROM search_history WHERE user_id = :uid"
        params = {"uid": "admin"}
        if tab_type:
            sql += " AND tab_type = :tab"
            params["tab"] = tab_type
        await session.execute(text(sql), params)
        await session.commit()
    return {"status": "deleted"}


@router.delete("/{history_id}")
async def delete_history(history_id: str):
    async with async_session() as session:
        await session.execute(
            text("DELETE FROM search_history WHERE id = :id"),
            {"id": history_id},
        )
        await session.commit()
    return {"status": "deleted"}


@router.put("/{history_id}")
async def update_history(history_id: str, req: SaveHistoryRequest):
    async with async_session() as session:
        row = (await session.execute(
            text("SELECT id FROM search_history WHERE id = :id"),
            {"id": history_id},
        )).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="History not found")
        await session.execute(
            text("""
                UPDATE search_history SET
                    record_name = :name,
                    search_params = :params,
                    tab_type = :tab,
                    created_at = NOW()
                WHERE id = :id
            """),
            {
                "id": history_id,
                "name": req.record_name,
                "tab": req.tab_type,
                "params": json.dumps(req.search_params),
            },
        )
        await session.commit()
    return {"id": history_id, "record_name": req.record_name, "created_at": datetime.now(timezone.utc).isoformat()}
