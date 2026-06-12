import pytest
from services.github_verifier import _parse_response, _build_candidate_text


def test_parse_response_with_match_reason():
    raw = '{"verified": true, "match_reason": "Bio提及FlashAttention开发", "evaluation": "NVIDIA工程师"}'
    result = _parse_response(raw)
    assert result["verified"] is True
    assert result["match_reason"] == "Bio提及FlashAttention开发"
    assert result["evaluation"] == "NVIDIA工程师"


def test_parse_response_false():
    raw = '{"verified": false, "match_reason": "无相关项目经验", "evaluation": "前端开发"}'
    result = _parse_response(raw)
    assert result["verified"] is False
    assert result["match_reason"] == "无相关项目经验"
    assert result["evaluation"] == "前端开发"


def test_parse_response_with_extra_text():
    raw = '好的：\n\n{"verified": true, "match_reason": "Intel工程师", "evaluation": "熟悉分布式训练"}\n\n以上。'
    result = _parse_response(raw)
    assert result["verified"] is True
    assert result["match_reason"] == "Intel工程师"


def test_parse_response_malformed():
    raw = "not json at all"
    result = _parse_response(raw)
    assert result["verified"] is None
    assert result["evaluation"] == "解析失败"
    assert result["match_reason"] == ""


def test_parse_response_missing_fields():
    raw = '{"verified": true}'
    result = _parse_response(raw)
    assert result["verified"] is True
    assert result["evaluation"] == ""
    assert result["match_reason"] == ""


def test_build_candidate_text_contains_fields():
    candidate = {
        "name": "Wang Yi",
        "github_username": "sywangyi",
        "company": "Intel",
        "blog": "https://example.com",
        "location": "Beijing",
        "bio": "Software Engineer at Intel",
        "repos": {
            "huggingface/transformers": {
                "description": "State-of-the-art ML framework",
                "stars": 161030,
                "html_url": "https://github.com/huggingface/transformers",
            }
        },
    }
    text = _build_candidate_text(candidate)
    assert "Wang Yi" in text
    assert "sywangyi" in text
    assert "Intel" in text
    assert "transformers" in text
    assert "★" in text


def test_build_candidate_text_empty_repos():
    candidate = {"name": "Test", "repos": {}}
    text = _build_candidate_text(candidate)
    assert "Test" in text
    assert "贡献仓库：" in text
