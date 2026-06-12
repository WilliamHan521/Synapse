import pytest
from unittest.mock import patch
import httpx


def _mock_response(status: int, json_data: dict) -> httpx.Response:
    req = httpx.Request("GET", "http://example.com")
    return httpx.Response(status, json=json_data, request=req)


@pytest.mark.asyncio
async def test_search_papers_returns_list():
    mock_data = {
        "data": [
            {
                "paperId": "abc123",
                "title": "Test Paper on RLHF",
                "abstract": "A test abstract",
                "year": 2025,
                "authors": [{"authorId": "auth1", "name": "Jane Doe"}]
            }
        ],
        "total": 1
    }
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = _mock_response(200, mock_data)
        from services.s2_client import search_papers
        result = await search_papers("RLHF", limit=10)
        assert len(result["data"]) == 1
        assert result["data"][0]["paperId"] == "abc123"


@pytest.mark.asyncio
async def test_search_papers_with_all_params():
    mock_data = {"data": [], "total": 0}
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = _mock_response(200, mock_data)
        from services.s2_client import search_papers
        result = await search_papers(
            query="DPO",
            limit=20,
            year_from=2023,
            year_to=2026,
            offset=40,
            fields_of_study="Computer Science",
            open_access_pdf=True,
            publication_types="Conference,JournalArticle",
        )
        assert len(result["data"]) == 0


@pytest.mark.asyncio
async def test_get_author_returns_author_data():
    mock_data = {"authorId": "auth1", "name": "Jane Doe", "paperCount": 15}
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = _mock_response(200, mock_data)
        from services.s2_client import get_author
        result = await get_author("auth1")
        assert result["name"] == "Jane Doe"


@pytest.mark.asyncio
async def test_get_author_returns_none_on_not_found():
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = _mock_response(404, {"error": "not found"})
        from services.s2_client import get_author
        result = await get_author("nonexistent")
        assert result is None
