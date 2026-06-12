import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch


@pytest.mark.asyncio
async def test_post_crawl_returns_task_id():
    with patch("api.crawl._process_crawl_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/crawl", json={
                "source": "s2",
                "query": "RLHF",
                "max_papers": 10,
                "year_from": 2023,
                "year_to": 2026
            })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert "message" in data


@pytest.mark.asyncio
async def test_post_crawl_with_filter_chinese():
    with patch("api.crawl._process_crawl_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/crawl", json={
                "source": "s2",
                "query": "LLM alignment",
                "max_papers": 20,
                "year_from": 2023,
                "year_to": 2026,
                "skip_embedding": True,
                "filter_chinese": True
            })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"


@pytest.mark.asyncio
async def test_post_crawl_invalid_source_returns_422():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/crawl", json={
            "source": "invalid",
            "query": "RLHF",
            "max_papers": 10
        })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_post_crawl_with_advanced_params():
    with patch("api.crawl._process_crawl_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/crawl", json={
                "source": "s2",
                "query": "direct preference optimization",
                "max_papers": 50,
                "offset": 20,
                "year_from": 2023,
                "year_to": 2026,
                "fields_of_study": "Computer Science",
                "publication_types": "Conference,JournalArticle",
                "open_access_pdf": True,
                "skip_embedding": True,
                "filter_chinese": True,
            })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
