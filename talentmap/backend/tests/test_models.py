import pytest
from models.database import Author, Paper, Institution, Topic, AuthorPaper, AuthorTopic, AuthorRelation, PaperCitation, OutreachRecord
from sqlalchemy.dialects.postgresql import ARRAY


def test_author_table_name():
    assert Author.__tablename__ == "authors"


def test_paper_table_name():
    assert Paper.__tablename__ == "papers"


def test_institution_table_name():
    assert Institution.__tablename__ == "institutions"


def test_topic_table_name():
    assert Topic.__tablename__ == "topics"


def test_author_has_required_columns():
    cols = [c.name for c in Author.__table__.columns]
    assert "id" in cols
    assert "name" in cols
    assert "s2_author_id" in cols
    assert "email" in cols
    assert "email_status" in cols
    assert "keywords" in cols


def test_paper_has_embedding_column():
    cols = [c.name for c in Paper.__table__.columns]
    assert "embedding" in cols
    assert "title" in cols
    assert "doi" in cols


def test_author_keywords_is_array():
    col = Author.__table__.columns["keywords"]
    assert isinstance(col.type, ARRAY)


def test_author_paper_table_name():
    assert AuthorPaper.__tablename__ == "author_papers"


def test_outreach_record_table_name():
    assert OutreachRecord.__tablename__ == "outreach_records"


def test_outreach_record_has_status_column():
    cols = [c.name for c in OutreachRecord.__table__.columns]
    assert "status" in cols
    assert "batch_id" in cols
    assert "candidate_name" in cols
    assert "candidate_email" in cols


def test_author_relation_has_type_column():
    cols = [c.name for c in AuthorRelation.__table__.columns]
    assert "relation_type" in cols
    assert "source_author_id" in cols
    assert "target_author_id" in cols
