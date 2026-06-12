from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from models.base import async_session
from models.database import Author, Paper, AuthorPaper, Institution

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


@router.get("/{candidate_id}")
async def get_candidate(candidate_id: str):
    async with async_session() as session:
        result = await session.execute(
            select(Author).where(Author.id == candidate_id)
        )
        author = result.scalar_one_or_none()
        if not author:
            raise HTTPException(status_code=404, detail="Candidate not found")
        papers_sql = (
            select(Paper)
            .join(AuthorPaper)
            .where(AuthorPaper.author_id == candidate_id)
            .order_by(Paper.year.desc())
        )
        papers_result = await session.execute(papers_sql)
        recent_papers = [
            {"title": p.title, "year": p.year, "venue": p.venue}
            for (p,) in papers_result.all()
        ]
        affiliation = ""
        if author.institution_id:
            inst_result = await session.execute(
                select(Institution).where(Institution.id == author.institution_id)
            )
            inst = inst_result.scalar_one_or_none()
            if inst:
                affiliation = inst.name
        return {
            "id": str(author.id),
            "name": author.name,
            "affiliation": affiliation,
            "topics": author.keywords or [],
            "paper_count": author.paper_count,
            "citation_count": author.citation_count,
            "h_index": author.h_index,
            "has_email": author.email_status in ("available", "inferred", "found"),
            "email_status": author.email_status,
            "recent_papers": recent_papers,
            "coauthors": [],
        }


@router.get("/{candidate_id}/papers")
async def get_candidate_papers(candidate_id: str):
    async with async_session() as session:
        sql = select(Paper).join(AuthorPaper).where(AuthorPaper.author_id == candidate_id).order_by(Paper.year.desc()).limit(50)
        result = await session.execute(sql)
        papers = result.all()
        return [
            {
                "id": str(p.id),
                "title": p.title,
                "year": p.year,
                "venue": p.venue,
                "citation_count": p.citation_count,
            }
            for (p,) in papers
        ]


@router.get("/{candidate_id}/relations")
async def get_candidate_relations(candidate_id: str):
    async with async_session() as session:
        from sqlalchemy import text as sa_text
        coauthor_sql = sa_text("""
            SELECT DISTINCT a2.name
            FROM author_relations ar
            JOIN authors a2 ON a2.id = ar.target_author_id
            WHERE ar.source_author_id = :aid AND ar.relation_type = 'COAUTHOR_WITH'
            LIMIT 20
        """)
        result = await session.execute(coauthor_sql, {"aid": candidate_id})
        coauthors = [r[0] for r in result.all()]
        return {"coauthors": coauthors, "affiliations": []}
