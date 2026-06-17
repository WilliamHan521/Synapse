import pytest
from unittest.mock import AsyncMock, patch
from services.paper_verifier import _parse_response, verify_paper_candidate


def test_parse_response_valid():
    raw = '{"score": 85, "verified": true, "match_reason": "match", "evaluation": "good", "cn_tags": ["AI"], "en_tags": ["AI"]}'
    result = _parse_response(raw)
    assert result["verified"] is True
    assert result["score"] == 85
    assert result["cn_tags"] == ["AI"]


def test_parse_response_invalid():
    raw = "not json"
    result = _parse_response(raw)
    assert result["verified"] is None
    assert result["evaluation"] == "解析失败"


def test_parse_response_score_clamp():
    raw = '{"score": 150, "verified": true}'
    result = _parse_response(raw)
    assert result["score"] == 100


@pytest.mark.asyncio
async def test_verify_paper_candidate_no_prompt():
    with patch("services.paper_verifier.PAPER_VERIFY_SYSTEM_PROMPT", ""):
        result = await verify_paper_candidate(None, None)
        assert result["verified"] is None
        assert "提示词文件缺失" in result["evaluation"]
