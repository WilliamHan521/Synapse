import sys, json, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import text
from models.base import async_session
from models.database import TalentCategory

TAXONOMY_FILE = Path(__file__).resolve().parent.parent.parent / "doc" / "talent_scarcity_taxonomy.json"


async def import_taxonomy():
    with open(TAXONOMY_FILE, encoding="utf-8") as f:
        items = json.load(f)

    async with async_session() as session:
        inserted = 0
        skipped = 0
        for item in items:
            category = item["category"]
            sub_category = item["sub_category"]
            score = item["scarcity_score"]

            result = await session.execute(
                text("SELECT id FROM talent_categories WHERE category = :cat AND sub_category = :sub"),
                {"cat": category, "sub": sub_category},
            )
            if result.scalar_one_or_none():
                skipped += 1
                continue

            session.add(TalentCategory(
                category=category,
                sub_category=sub_category,
                scarcity_score=score,
            ))
            inserted += 1

        await session.commit()
        print(f"导入完成: 新增 {inserted} 条, 跳过 {skipped} 条 (已存在)")


if __name__ == "__main__":
    asyncio.run(import_taxonomy())
