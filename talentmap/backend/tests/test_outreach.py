import pytest
from unittest.mock import AsyncMock, patch
import uuid


@pytest.mark.asyncio
async def test_create_outreach_record():
    mock_session = AsyncMock()
    from services.outreach import create_outreach_record
    record = await create_outreach_record(
        session=mock_session,
        batch_id=uuid.uuid4(),
        author_id=uuid.uuid4(),
        candidate_name="Jane Doe",
        candidate_email="jane@example.com",
        candidate_affiliation="Stanford",
        candidate_topics=["RLHF"],
        outreach_subject="Invitation",
        outreach_body="Dear Jane...",
        target_company="ByteDance",
        target_role="Researcher",
        status="sent"
    )
    mock_session.add.assert_called_once()
    assert record.candidate_name == "Jane Doe"
