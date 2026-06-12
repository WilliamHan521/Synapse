import pytest
from unittest.mock import patch, MagicMock
import httpx

MOCK_ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2501.00001</id>
    <title>Test Paper on RLHF</title>
    <summary>A test abstract about RLHF.</summary>
    <author><name>Jane Doe</name></author>
    <link title="pdf" href="http://arxiv.org/pdf/2501.00001"/>
    <published>2025-01-15T00:00:00Z</published>
  </entry>
</feed>"""


def _mock_response(status: int, text: str = None, content: bytes = None) -> httpx.Response:
    req = httpx.Request("GET", "http://example.com")
    return httpx.Response(status, text=text, content=content, request=req)


@pytest.mark.asyncio
async def test_search_arxiv_returns_list():
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = _mock_response(200, text=MOCK_ARXIV_XML)
        from services.arxiv_client import search_arxiv
        result = await search_arxiv("RLHF", max_results=5)
        assert len(result) == 1
        assert result[0]["title"] == "Test Paper on RLHF"


@pytest.mark.asyncio
async def test_fetch_pdf_first_page_returns_text():
    mock_text = "Author email: jane@example.com\nAbstract text here..."
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = _mock_response(200, content=b"fake_pdf_bytes")
        with patch("fitz.open") as mock_fitz:
            mock_doc = MagicMock()
            mock_page = MagicMock()
            mock_page.get_text.return_value = mock_text
            mock_doc.__getitem__.return_value = mock_page
            mock_fitz.return_value = mock_doc
            from services.arxiv_client import fetch_pdf_first_page_text
            result = await fetch_pdf_first_page_text("2501.00001")
            assert "jane@example.com" in result
