import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_send_email_calls_smtp():
    with patch("aiosmtplib.SMTP", new_callable=MagicMock) as mock_smtp_class:
        mock_smtp = AsyncMock()
        mock_smtp.__aenter__ = AsyncMock(return_value=mock_smtp)
        mock_smtp.__aexit__ = AsyncMock(return_value=False)
        mock_smtp_class.return_value = mock_smtp
        from services.smtp_service import send_email
        result = await send_email(
            to_email="test@example.com",
            subject="Test Subject",
            body="Test Body",
            from_name="Recruiter"
        )
        assert result is True
        mock_smtp.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_send_email_failure_returns_false():
    with patch("aiosmtplib.SMTP", new_callable=MagicMock) as mock_smtp_class:
        mock_smtp = AsyncMock()
        mock_smtp.__aenter__ = AsyncMock(return_value=mock_smtp)
        mock_smtp.__aexit__ = AsyncMock(return_value=False)
        mock_smtp.send_message.side_effect = Exception("SMTP error")
        mock_smtp_class.return_value = mock_smtp
        from services.smtp_service import send_email
        result = await send_email(
            to_email="test@example.com",
            subject="Test",
            body="Test",
            from_name="Recruiter"
        )
        assert result is False
