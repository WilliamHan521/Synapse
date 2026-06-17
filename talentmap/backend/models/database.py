import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Text, Integer, Float, Boolean, ForeignKey, DateTime, JSON, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from models.base import Base


class Institution(Base):
    __tablename__ = "institutions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, unique=True, nullable=False)
    domain = Column(Text, nullable=True)
    authors = relationship("Author", back_populates="institution")


class Topic(Base):
    __tablename__ = "topics"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, unique=True, nullable=False)
    category = Column(Text, nullable=True)


class Author(Base):
    __tablename__ = "authors"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    s2_author_id = Column(Text, unique=True, nullable=False)
    institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=True)
    email = Column(Text, nullable=True)
    email_status = Column(Text, default="missing")
    email_source = Column(Text, nullable=True)
    email_verified = Column(Boolean, default=False)
    keywords = Column(ARRAY(Text), default=[])
    paper_count = Column(Integer, default=0)
    citation_count = Column(Integer, default=0)
    h_index = Column(Float, nullable=True)
    s2_raw = Column(JSON, default={})
    last_updated = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    institution = relationship("Institution", back_populates="authors")

    affiliations = Column(ARRAY(Text), default=[])
    homepage_url = Column(Text, nullable=True)
    llm_verified = Column(Boolean, nullable=True, default=None)
    llm_evaluation = Column(Text, nullable=True)
    llm_match_reason = Column(Text, nullable=True)
    llm_score = Column(Integer, nullable=True)
    skill_tags = Column(JSON, default={})
    verified_at = Column(DateTime(timezone=True), nullable=True)


class Paper(Base):
    __tablename__ = "papers"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(Text, nullable=False)
    abstract = Column(Text, nullable=True)
    doi = Column(Text, unique=True, nullable=True)
    arxiv_id = Column(Text, unique=True, nullable=True)
    venue = Column(Text, nullable=True)
    year = Column(Integer, nullable=True)
    citation_count = Column(Integer, default=0)
    url = Column(Text, nullable=True)
    embedding = Column(Vector(1024), nullable=True)
    topics = Column(ARRAY(Text), default=[])
    authors_raw = Column(JSON, default=[])
    s2_raw = Column(JSON, default={})
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    publication_types = Column(ARRAY(Text), default=[])
    tldr = Column(Text, nullable=True)
    arxiv_comment = Column(Text, nullable=True)
    arxiv_categories = Column(ARRAY(Text), default=[])
    arxiv_doi = Column(Text, nullable=True)
    published_date = Column(DateTime(timezone=True), nullable=True)


class AuthorPaper(Base):
    __tablename__ = "author_papers"
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), primary_key=True)
    paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    author_order = Column(Integer, nullable=True)
    author_email = Column(Text, nullable=True)


class AuthorTopic(Base):
    __tablename__ = "author_topics"
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), primary_key=True)
    topic_id = Column(UUID(as_uuid=True), ForeignKey("topics.id"), primary_key=True)
    relevance_score = Column(Float, nullable=True)


class AuthorRelation(Base):
    __tablename__ = "author_relations"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=False)
    target_author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=False)
    relation_type = Column(Text, nullable=False)
    weight = Column(Integer, nullable=True)
    first_year = Column(Integer, nullable=True)
    last_year = Column(Integer, nullable=True)


class PaperCitation(Base):
    __tablename__ = "paper_citations"
    citing_paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    cited_paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    year = Column(Integer, nullable=True)


class SendJob(Base):
    __tablename__ = "send_jobs"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company = Column(Text, nullable=False)
    role = Column(Text, nullable=False)
    jd = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TalentCategory(Base):
    __tablename__ = "talent_categories"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category = Column(Text, nullable=False)
    sub_category = Column(Text, nullable=False)
    scarcity_score = Column(Float, nullable=False)
    __table_args__ = (UniqueConstraint("category", "sub_category"),)


class PaperCategory(Base):
    __tablename__ = "paper_categories"
    paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    sub_category = Column(Text, primary_key=True)


class AuthorCategory(Base):
    __tablename__ = "author_categories"
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), primary_key=True)
    sub_category = Column(Text, primary_key=True)


class OutreachRecord(Base):
    __tablename__ = "outreach_records"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id = Column(UUID(as_uuid=True), nullable=False)
    job_id = Column(UUID(as_uuid=True), ForeignKey("send_jobs.id"), nullable=True)
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=True)
    candidate_name = Column(Text, nullable=False)
    candidate_email = Column(Text, nullable=False)
    candidate_affiliation = Column(Text, nullable=True)
    candidate_topics = Column(ARRAY(Text), default=[])
    papers_used = Column(JSON, default=[])
    outreach_subject = Column(Text, nullable=True)
    outreach_body = Column(Text, nullable=True)
    target_company = Column(Text, nullable=True)
    target_role = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    status = Column(Text, default="pending")
    error_message = Column(Text, nullable=True)


class CandidateEmbedding(Base):
    __tablename__ = "candidate_embeddings"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_type = Column(Text, nullable=False)
    source_id = Column(UUID(as_uuid=True), nullable=False)
    email = Column(Text, nullable=False)
    name = Column(Text, nullable=True)
    summary_text = Column(Text, nullable=True)
    embedding = Column(Vector(1024), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("source_type", "source_id", name="uq_candidate_source"),)


class GithubAuthor(Base):
    __tablename__ = "github_authors"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, nullable=False)
    name = Column(Text, nullable=True)
    github_id = Column(Integer, nullable=True)
    github_username = Column(Text, nullable=True)
    github_url = Column(Text, nullable=True)
    avatar_url = Column(Text, nullable=True)
    company = Column(Text, nullable=True)
    blog = Column(Text, nullable=True)
    location = Column(Text, nullable=True)
    bio = Column(Text, nullable=True)
    search_query = Column(Text, nullable=False)
    search_mode = Column(Text, nullable=False)
    repo_names = Column(ARRAY(Text), default=[])
    repos = Column(JSON, default={})
    llm_verified = Column(Boolean, nullable=True, default=None)
    llm_evaluation = Column(Text, nullable=True)
    llm_match_reason = Column(Text, nullable=True)
    llm_score = Column(Integer, nullable=True)
    commit_count = Column(Integer, default=0)
    sub_category = Column(Text, nullable=True)
    first_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    skill_tags = Column(JSON, default={})
    raw_data = Column(JSON, default={})
    followers = Column(Integer, default=0)
    public_repos = Column(Integer, default=0)
    hireable = Column(Boolean, nullable=True, default=None)
    account_created_at = Column(DateTime(timezone=True), nullable=True)
    twitter_username = Column(Text, nullable=True)
    __table_args__ = (UniqueConstraint("email"),)


class GithubRepo(Base):
    __tablename__ = "github_repos"
    repo_full_name = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    owner = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    language = Column(Text, nullable=True)
    topics = Column(ARRAY(Text), default=[])
    stars = Column(Integer, default=0)
    html_url = Column(Text, nullable=True)
    fork = Column(Boolean, default=False)
    pushed_at = Column(DateTime(timezone=True), nullable=True)
    crawled_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class GithubAuthorRepo(Base):
    __tablename__ = "github_author_repos"
    author_id = Column(UUID(as_uuid=True), ForeignKey("github_authors.id", ondelete="CASCADE"), primary_key=True)
    repo_full_name = Column(Text, ForeignKey("github_repos.repo_full_name"), primary_key=True)
    is_own = Column(Boolean, default=False)
    commit_count = Column(Integer, default=0)
    recent_commits = Column(ARRAY(Text), default=[])
    first_commit_at = Column(DateTime(timezone=True), nullable=True)
    last_commit_at = Column(DateTime(timezone=True), nullable=True)


class GithubRepoState(Base):
    __tablename__ = "github_repo_state"
    repo_full_name = Column(Text, primary_key=True)
    newest_sha = Column(Text, nullable=True)
    newest_date = Column(DateTime(timezone=True), nullable=True)
    oldest_sha = Column(Text, nullable=True)
    oldest_date = Column(DateTime(timezone=True), nullable=True)
    processed_count = Column(Integer, default=0)
    last_checked = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class GithubSearchHistory(Base):
    __tablename__ = "github_search_history"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    search_query = Column(Text, nullable=False)
    search_mode = Column(Text, nullable=False)
    repos_found = Column(Integer, default=0)
    repos_skipped = Column(Integer, default=0)
    people_new = Column(Integer, default=0)
    people_total = Column(Integer, default=0)
    duration_seconds = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class KeywordConversionRecord(Base):
    __tablename__ = "keyword_conversion_records"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Text, nullable=False, default="admin")
    record_name = Column(Text, nullable=False)
    keyword = Column(Text, nullable=False)
    company_name = Column(Text, nullable=True)
    job_title = Column(Text, nullable=True)
    job_jd = Column(Text, nullable=True)
    additional_info = Column(Text, nullable=True)
    general_keywords = Column(ARRAY(Text), default=[])
    github_keywords = Column(ARRAY(Text), default=[])
    s2_keywords = Column(ARRAY(Text), default=[])
    competitor_companies = Column(ARRAY(Text), default=[])
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SearchHistory(Base):
    __tablename__ = "search_history"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Text, nullable=False, default="admin")
    record_name = Column(Text, nullable=False)
    tab_type = Column(Text, nullable=False)
    search_params = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class QueryEmbeddingCache(Base):
    __tablename__ = "query_embedding_cache"
    query_text = Column(Text, primary_key=True)
    embedding = Column(Vector(1024), nullable=False)
    hit_count = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_used_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class JobPreset(Base):
    __tablename__ = "job_presets"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    company = Column(Text, nullable=False)
    role = Column(Text, nullable=False)
    jd = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
