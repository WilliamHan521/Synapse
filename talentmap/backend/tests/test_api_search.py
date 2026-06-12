import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_search_returns_results():
    mock_results = [{"id": "uuid1", "name": "Jane Doe", "affiliation": "Stanford",
                     "topics": ["RLHF"], "paper_count": 10, "citation_count": 100,
                     "h_index": 5.0, "has_email": True}]
    with patch("api.search._do_search") as mock_search:
        mock_search.return_value = (mock_results, 1, "fulltext")
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/search", json={
                "query": "RLHF",
                "page": 1,
                "page_size": 20,
                "min_papers": 3,
                "sort_by": "relevance"
            })
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["search_mode"] == "fulltext"
        assert len(data["results"]) == 1


@pytest.mark.asyncio
async def test_search_empty_query_returns_200():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/search", json={
            "query": "",
            "page": 1,
            "page_size": 20
        })
    assert response.status_code == 200
