from fastapi import APIRouter
from sqlalchemy import text
from models.base import async_session

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("")
async def list_categories():
    async with async_session() as session:
        rows = (await session.execute(
            text("SELECT category, sub_category, scarcity_score FROM talent_categories ORDER BY category, scarcity_score DESC")
        )).all()

        sub_names = [r[1] for r in rows]

        paper_counts = {}
        if sub_names:
            paper_result = await session.execute(
                text("SELECT ac.sub_category, COUNT(DISTINCT ac.author_id) FROM author_categories ac WHERE ac.sub_category = ANY(:subs) GROUP BY ac.sub_category"),
                {"subs": sub_names},
            )
            for row in paper_result:
                paper_counts[row[0]] = row[1]

        github_counts = {}
        if sub_names:
            github_result = await session.execute(
                text("SELECT sub_category, COUNT(*) FROM github_authors WHERE sub_category = ANY(:subs) GROUP BY sub_category"),
                {"subs": sub_names},
            )
            for row in github_result:
                github_counts[row[0]] = row[1]

        tree: dict[str, list[dict]] = {}
        for row in rows:
            cat = row[0]
            sub = row[1]
            tree.setdefault(cat, []).append({
                "sub_category": sub,
                "scarcity_score": row[2],
                "paper_count": paper_counts.get(sub, 0),
                "github_count": github_counts.get(sub, 0),
            })

        return [
            {"category": cat, "items": subs}
            for cat, subs in tree.items()
        ]
