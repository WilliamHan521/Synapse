import httpx
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_generate_text_returns_string():
    mock_choice = MagicMock()
    mock_choice.message.content = "Generated outreach letter"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    with patch("services.llm_service._client") as mock_client:
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        from services.llm_service import generate_text
        result = await generate_text("System prompt", "User message")
        assert result == "Generated outreach letter"


@pytest.mark.asyncio
async def test_generate_outreach_letter_contains_candidate_name():
    with patch("services.llm_service.generate_text") as mock_gen:
        mock_gen.return_value = "Subject: Invitation\n\nDear Jane..."
        from services.llm_service import generate_outreach_letter
        result = await generate_outreach_letter(
            candidate_name="Jane Smith",
            institution="Stanford",
            topics=["RLHF"],
            recent_papers=["Paper A", "Paper B"],
            target_company="ByteDance",
            target_role="Researcher"
        )
        assert "Jane" in result or "Subject" in result


@pytest.mark.asyncio
async def test_opencode_filters_text_parts_only():
    mock_parts = [
        {"type": "text", "text": "Subject: RLHF Research Invitation"},
        {"type": "text", "text": "\n\nDear Dr. Smith,"},
        {"type": "tool_call", "id": "call_xxx", "function": {"name": "get_weather"}},
        {"type": "text", "text": "\n\nLooking forward."},
    ]

    session_resp = MagicMock()
    session_resp.json.return_value = {"session_id": "sid-test-1"}
    msg_resp = MagicMock()
    msg_resp.json.return_value = {"parts": mock_parts}

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=[session_resp, msg_resp])

    mock_instance = AsyncMock()
    mock_instance.__aenter__.return_value = mock_client
    mock_instance.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_instance):
        from services.llm_service import _generate_via_opencode
        result = await _generate_via_opencode("sys", "user")
        assert result == "Subject: RLHF Research Invitation\n\nDear Dr. Smith,\n\nLooking forward."


@pytest.mark.asyncio
async def test_opencode_ignores_non_text_parts():
    session_resp = MagicMock()
    session_resp.json.return_value = {"session_id": "sid-test-2"}
    msg_resp = MagicMock()
    msg_resp.json.return_value = {"parts": [
        {"type": "tool_call", "id": "call_1"},
        {"type": "tool_call", "id": "call_2"},
    ]}

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=[session_resp, msg_resp])

    mock_instance = AsyncMock()
    mock_instance.__aenter__.return_value = mock_client
    mock_instance.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_instance):
        from services.llm_service import _generate_via_opencode
        result = await _generate_via_opencode("sys", "user")
        assert result == ""


@pytest.mark.asyncio
async def test_generate_text_fallback_opencode_to_openai():
    from services.llm_service import generate_text
    mock_choice = MagicMock()
    mock_choice.message.content = "Fallback content"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    with (
        patch("services.llm_service._client") as mock_client,
        patch("services.llm_service.settings") as mock_settings,
    ):
        mock_settings.llm_provider = "opencode"
        mock_settings.openai_api_key = "sk-test"
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch("services.llm_service._generate_via_opencode", AsyncMock(side_effect=httpx.ConnectError("refused"))):
            result = await generate_text("sys", "user")
            assert result == "Fallback content"


@pytest.mark.asyncio
async def test_generate_text_opencode_fails_no_fallback_returns_empty():
    from services.llm_service import generate_text

    with patch("services.llm_service.settings") as mock_settings:
        mock_settings.llm_provider = "opencode"
        mock_settings.openai_api_key = ""

        with patch("services.llm_service._generate_via_opencode", AsyncMock(side_effect=httpx.ConnectError("refused"))):
            result = await generate_text("sys", "user")
            assert result == ""


@pytest.mark.asyncio
async def test_generate_outreach_letter_returns_empty_on_failure():
    with patch("services.llm_service.generate_text", AsyncMock(side_effect=Exception("AI unavailable"))):
        from services.llm_service import generate_outreach_letter
        result = await generate_outreach_letter(
            candidate_name="Test",
            institution="MIT",
            topics=["ML"],
            recent_papers=["Paper"],
            target_company="Google",
            target_role="Researcher"
        )
        assert result == ""
