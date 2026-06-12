import sys, asyncio, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import text
from models.base import async_session


async def populate(sub_category: str):
    categories = [c.strip() for c in sub_category.split(",") if c.strip()]
    print(f"使用子类: {categories}")

    async with async_session() as session:
        rows = await session.execute(
            text("SELECT DISTINCT ap.paper_id, ap.author_id FROM author_papers ap")
        )
        pairs = rows.all()
        print(f"找到 {len(pairs)} 条 paper-author 关系")

        pc_count = 0
        ac_count = 0
        for cat in categories:
            for paper_id, author_id in pairs:
                await session.execute(
                    text("INSERT INTO paper_categories (paper_id, sub_category) VALUES (:pid, :cat) ON CONFLICT DO NOTHING"),
                    {"pid": paper_id, "cat": cat},
                )
                pc_count += 1
                await session.execute(
                    text("INSERT INTO author_categories (author_id, sub_category) VALUES (:aid, :cat) ON CONFLICT DO NOTHING"),
                    {"aid": author_id, "cat": cat},
                )
                ac_count += 1

        await session.commit()
        print(f"完成: paper_categories 写入 {pc_count} 条, author_categories 写入 {ac_count} 条")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="回填论文/作者分类数据")
    parser.add_argument("--sub-category", default="强化学习与深度推理",
                        help="要分配的子类名称，逗号分隔支持多分类")
    args = parser.parse_args()
    asyncio.run(populate(args.sub_category))
