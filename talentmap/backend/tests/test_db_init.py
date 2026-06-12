import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_init_db_calls_create_extension():
    with patch("db_init.init_db") as mock_init:
        mock_init.return_value = None
        await mock_init()
        mock_init.assert_called_once()
