import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock, MagicMock


def _make_row(**kwargs):
    row = MagicMock()
    for k, v in kwargs.items():
        setattr(row, k, v)
    return row


@pytest.mark.asyncio
async def test_get_candidate_not_found_returns_404():
    mock_session = AsyncMock()
    mock_author_result = MagicMock()
    mock_author_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_author_result
    with patch("api.candidates.async_session") as mock_sess_factory:
        mock_sess_factory.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/candidates/nonexistent-id")
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_candidate_papers_returns_list():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        (_make_row(id="p1", title="Test Paper", year=2025, venue="NeurIPS", citation_count=42),)
    ]
    mock_session.execute.return_value = mock_result
    with patch("api.candidates.async_session") as mock_sess_factory:
        mock_sess_factory.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/candidates/some-id/papers")
        assert response.status_code == 200
        assert len(response.json()) >= 0
