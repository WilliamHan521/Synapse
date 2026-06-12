import pytest
from unittest.mock import AsyncMock, MagicMock


def _make_row(**kwargs):
    row = MagicMock()
    for k, v in kwargs.items():
        setattr(row, k, v)
    return row


@pytest.mark.asyncio
async def test_fulltext_search_returns_results():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        _make_row(id="uuid1", name="Jane Doe", affiliation="Stanford",
                  topics=["RLHF"], paper_count=10, citation_count=100, h_index=5.0,
                  email="jane@stanford.edu", email_status="available")
    ]
    mock_session.execute.return_value = mock_result
    from services.search_service import fulltext_search
    results = await fulltext_search(mock_session, "RLHF", limit=20)
    assert len(results) == 1
    assert results[0]["name"] == "Jane Doe"


@pytest.mark.asyncio
async def test_vector_search_returns_results():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        _make_row(id="uuid1", name="Alice Wang", affiliation="MIT",
                  topics=["pretraining"], paper_count=8, citation_count=200,
                  h_index=10.0, email=None, email_status="missing")
    ]
    mock_session.execute.return_value = mock_result
    from services.search_service import vector_search
    results = await vector_search(mock_session, [0.1] * 1536, limit=20)
    assert len(results) == 1
    assert results[0]["name"] == "Alice Wang"


@pytest.mark.asyncio
async def test_fulltext_search_papers_include_year_and_venue():
    mock_session = AsyncMock()
    mock_execute = MagicMock()
    mock_execute.all.side_effect = [
        [MagicMock(id="uuid1", name="Jane Doe", affiliation="Stanford",
                   topics=["RLHF"], paper_count=10, citation_count=100,
                   h_index=5.0, email="jane@stanford.edu", email_status="available")],
        [MagicMock(title="Paper 2025", year=2025, venue="NeurIPS", url="http://x.com"),
         MagicMock(title="Paper 2023", year=2023, venue="ICML", url="")],
    ]
    mock_session.execute.return_value = mock_execute
    from services.search_service import fulltext_search
    results = await fulltext_search(mock_session, "RLHF", limit=20)
    assert len(results) == 1
    assert len(results[0]["recent_papers"]) == 2
    assert results[0]["recent_papers"][0]["year"] == 2025
    assert results[0]["recent_papers"][0]["venue"] == "NeurIPS"


@pytest.mark.asyncio
async def test_fulltext_search_empty_result_returns_empty_list():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = []
    mock_session.execute.return_value = mock_result
    from services.search_service import fulltext_search
    results = await fulltext_search(mock_session, "xyznonexistent", limit=20)
    assert results == []
