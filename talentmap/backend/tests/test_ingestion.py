import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from models.database import Paper


@pytest.mark.asyncio
async def test_ingest_paper_creates_paper():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    with patch("services.ingestion.embed_text") as mock_embed:
        mock_embed.return_value = [0.1] * 1536
        from services.ingestion import ingest_paper
        paper_data = {
            "paperId": "abc123",
            "title": "Test Paper",
            "abstract": "A test abstract",
            "year": 2025,
            "citationCount": 10,
            "authors": [{"authorId": "auth1", "name": "Jane Doe"}],
            "venue": "NeurIPS"
        }
        result = await ingest_paper(mock_session, paper_data)
        mock_session.add.assert_called()
        assert result is not None


@pytest.mark.asyncio
async def test_ingest_paper_skips_existing_by_doi():
    mock_session = AsyncMock()
    with patch("services.ingestion.embed_text") as mock_embed:
        mock_embed.return_value = [0.1] * 1536
        from services.ingestion import ingest_paper
        paper_data = {
            "paperId": "abc123",
            "title": "Existing Paper",
            "abstract": "Test",
            "year": 2025,
            "citationCount": 5,
            "authors": [{"authorId": "auth1", "name": "Jane"}],
            "externalIds": {"DOI": "10.1234/abc"}
        }
        result = await ingest_paper(mock_session, paper_data)
        assert result is not None


@pytest.mark.asyncio
async def test_ingest_paper_generates_embedding():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    with patch("services.ingestion.embed_text") as mock_embed:
        mock_embed.return_value = [0.1] * 1536
        from services.ingestion import ingest_paper
        paper_data = {
            "paperId": "abc456",
            "title": "New RLHF Paper",
            "abstract": "A novel RLHF approach",
            "year": 2025,
            "citationCount": 3,
            "authors": [{"authorId": "auth2", "name": "Bob"}],
            "venue": "ICML"
        }
        result = await ingest_paper(mock_session, paper_data)
        mock_embed.assert_called_once()
        assert result is not None


@pytest.mark.asyncio
async def test_ingest_paper_skip_embedding():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    with patch("services.ingestion.embed_text") as mock_embed:
        from services.ingestion import ingest_paper
        paper_data = {
            "paperId": "abc789",
            "title": "Skip Embedding Test",
            "abstract": "Should not call embed API",
            "year": 2025,
            "citationCount": 1,
            "authors": [{"authorId": "auth3", "name": "Alice"}],
            "venue": "NeurIPS"
        }
        result = await ingest_paper(mock_session, paper_data, skip_embedding=True)
        mock_embed.assert_not_called()
        assert result is not None
        assert result.embedding is None
