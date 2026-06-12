import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_embed_text_returns_1536_dim_vector():
    mock_embedding = [0.1] * 1536
    mock_data = MagicMock()
    mock_data.data = [type("Data", (), {"embedding": mock_embedding})()]
    with patch("services.embedding_service._client") as mock_client:
        mock_client.embeddings.create = AsyncMock(return_value=mock_data)
        from services.embedding_service import embed_text
        result = await embed_text("RLHF research")
        assert len(result) == 1536
        assert isinstance(result, list)


@pytest.mark.asyncio
async def test_embed_text_handles_long_input():
    mock_embedding = [0.0] * 1536
    mock_data = MagicMock()
    mock_data.data = [type("Data", (), {"embedding": mock_embedding})()]
    with patch("services.embedding_service._client") as mock_client:
        mock_client.embeddings.create = AsyncMock(return_value=mock_data)
        from services.embedding_service import embed_text
        long_text = "research " * 5000
        result = await embed_text(long_text)
        assert len(result) == 1536
