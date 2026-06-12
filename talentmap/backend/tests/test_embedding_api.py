import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport
from main import app
from models.database import Paper
import uuid


@pytest.mark.asyncio
async def test_backfill_no_pending():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session.execute.return_value = mock_result

    with patch("api.embedding.async_session") as mock_async_session:
        mock_async_session.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/embedding/backfill")
        assert response.status_code == 200
        data = response.json()
        assert data["processed"] == 0
        assert data["message"] == "no papers with missing embeddings"


@pytest.mark.asyncio
async def test_backfill_processes_papers():
    mock_session = AsyncMock()
    paper1 = Paper(id=uuid.uuid4(), title="Paper One", abstract="Abstract one")
    paper2 = Paper(id=uuid.uuid4(), title="Paper Two", abstract="Abstract two")

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [paper1, paper2]
    mock_session.execute.return_value = mock_result

    with patch("api.embedding.async_session") as mock_async_session, \
         patch("api.embedding.embed_text") as mock_embed:
        mock_async_session.return_value.__aenter__.return_value = mock_session
        mock_embed.return_value = [0.1] * 1536

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/embedding/backfill")
        assert response.status_code == 200
        data = response.json()
        assert data["processed"] == 2
        assert data["failed"] == 0
        assert mock_embed.call_count == 2


@pytest.mark.asyncio
async def test_backfill_handles_failures():
    mock_session = AsyncMock()
    paper1 = Paper(id=uuid.uuid4(), title="Paper One", abstract="Abstract one")

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [paper1]
    mock_session.execute.return_value = mock_result

    with patch("api.embedding.async_session") as mock_async_session, \
         patch("api.embedding.embed_text") as mock_embed:
        mock_async_session.return_value.__aenter__.return_value = mock_session
        mock_embed.side_effect = Exception("API Error")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/embedding/backfill")
        assert response.status_code == 200
        data = response.json()
        assert data["processed"] == 0
        assert data["failed"] == 1
