import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_post_outreach_send_returns_task_id():
    with patch("api.outreach._process_outreach_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/outreach/send", json={
                "candidate_ids": ["uuid1", "uuid2"],
                "target_company": "ByteDance",
                "target_role": "Researcher",
                "user_email": "recruiter@test.com",
                "user_name": "Zhang Wei"
            })
        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["status"] in ("processing", "completed")


@pytest.mark.asyncio
async def test_get_outreach_task_returns_status():
    with patch("api.outreach._task_store", {}) as mock_store:
        mock_store["task-001"] = {"task_id": "task-001", "status": "completed", "total": 2, "sent": 2, "failed": 0, "results": []}
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/outreach/tasks/task-001")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"


@pytest.mark.asyncio
async def test_get_outreach_records_returns_list():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = []
    mock_session.execute.return_value = mock_result
    with patch("api.outreach.async_session") as mock_sess:
        mock_sess.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/outreach/records?page=1&page_size=20")
        assert response.status_code == 200
