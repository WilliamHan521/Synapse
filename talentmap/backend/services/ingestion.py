import logging
from typing import Optional
import uuid
from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import Paper, Author, AuthorPaper
from services.embedding_service import embed_text

logger = logging.getLogger(__name__)


async def ingest_paper(session: AsyncSession, paper_data: dict, skip_embedding: bool = False) -> Optional[Paper]:
    doi = paper_data.get("externalIds", {}).get("DOI")
    arxiv_id = paper_data.get("externalIds", {}).get("ArXiv")
    if doi:
        result = await session.execute(select(Paper).where(Paper.doi == doi))
        existing = result.scalar_one_or_none()
        if existing:
            return existing
    if arxiv_id:
        result = await session.execute(select(Paper).where(Paper.arxiv_id == arxiv_id))
        existing = result.scalar_one_or_none()
        if existing:
            return existing
    paper_id_val = paper_data.get("paperId")
    paper = Paper(
        id=uuid.uuid4(),
        title=paper_data.get("title", ""),
        abstract=paper_data.get("abstract", ""),
        doi=doi,
        arxiv_id=paper_data.get("externalIds", {}).get("ArXiv"),
        venue=paper_data.get("venue", ""),
        year=paper_data.get("year"),
        citation_count=paper_data.get("citationCount", 0),
        url=f"https://www.semanticscholar.org/paper/{paper_id_val}" if paper_id_val else None,
        authors_raw=paper_data.get("authors", []),
        s2_raw=paper_data,
    )
    if not skip_embedding:
        text_to_embed = f"{paper.title or ''} {paper.abstract or ''}"[:8000]
        if text_to_embed.strip():
            paper.embedding = await embed_text(text_to_embed)
    session.add(paper)
    return paper


async def ingest_author(session: AsyncSession, author_data: dict, paper_id: uuid.UUID, author_order: int = 0) -> tuple[Optional[Author], bool]:
    s2_id = author_data.get("authorId")
    if not s2_id:
        logger.warning(f"Skipping author '{author_data.get('name', 'unknown')}' with null authorId")
        return None, False
    result = await session.execute(select(Author).where(Author.s2_author_id == s2_id))
    author = result.scalar_one_or_none()
    is_new = False
    if not author:
        is_new = True
        author = Author(
            id=uuid.uuid4(),
            name=author_data.get("name", ""),
            s2_author_id=s2_id,
            paper_count=0,
            citation_count=0,
        )
        s2_email = author_data.get("email")
        if s2_email:
            author.email = s2_email
            author.email_status = "found"
            author.email_source = "s2_api"
        session.add(author)
        await session.flush()
    existing_link = await session.execute(
        select(AuthorPaper).where(
            AuthorPaper.author_id == author.id,
            AuthorPaper.paper_id == paper_id,
        )
    )
    if existing_link.scalar_one_or_none():
        return author, False
    link = AuthorPaper(
        author_id=author.id,
        paper_id=paper_id,
        author_order=author_order,
    )
    session.add(link)
    count_result = await session.execute(
        select(sa_func.count(AuthorPaper.paper_id)).where(AuthorPaper.author_id == author.id)
    )
    author.paper_count = count_result.scalar() or 0
    return author, is_new
