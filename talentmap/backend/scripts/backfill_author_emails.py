import sys, asyncio, logging, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import async_session
from services.arxiv_client import fetch_pdf_first_page_text
from services.email_extractor import extract_confirmed_email, extract_all_emails

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


def email_matches_name(email: str, author_name: str) -> bool:
    local_clean = re.sub(r'[._\-\d]', '', email.split("@")[0].lower())
    return any(part in local_clean for part in author_name.strip().lower().split())


async def _assign_single(session, paper_id, author_objs, email, seen, verified):
    if email in seen:
        return 0, 0
    seen.add(email)

    for author_id, author_name, author_email in author_objs:
        if email_matches_name(email, author_name):
            updated = 0
            if not author_email:
                await session.execute(
                    text("UPDATE authors SET email = :e, email_status = 'found', email_source = 'arxiv_pdf', email_verified = :v WHERE id = :aid AND (email IS NULL OR email = '')"),
                    {"e": email, "v": verified or True, "aid": author_id},
                )
                updated = 1
            r = await session.execute(
                text("UPDATE author_papers SET author_email = :email WHERE author_id = :aid AND paper_id = :pid AND (author_email IS NULL OR author_email = '')"),
                {"email": email, "aid": author_id, "pid": paper_id},
            )
            return updated, r.rowcount

    for author_id, author_name, author_email in author_objs:
        if not author_email:
            await session.execute(
                text("UPDATE authors SET email = :e, email_status = 'found', email_source = 'arxiv_pdf', email_verified = FALSE WHERE id = :aid AND (email IS NULL OR email = '')"),
                {"e": email, "aid": author_id},
            )
            r = await session.execute(
                text("UPDATE author_papers SET author_email = :email WHERE author_id = :aid AND paper_id = :pid AND (author_email IS NULL OR author_email = '')"),
                {"email": email, "aid": author_id, "pid": paper_id},
            )
            return 1, r.rowcount

    last_id = author_objs[-1][0]
    r = await session.execute(
        text("UPDATE author_papers SET author_email = :email WHERE author_id = :aid AND paper_id = :pid AND (author_email IS NULL OR author_email = '')"),
        {"email": email, "aid": last_id, "pid": paper_id},
    )
    return 0, r.rowcount


async def reextract_emails():
    logger.info("重新从 arXiv PDF 提取邮箱...")

    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT p.id as paper_id, p.arxiv_id
                FROM papers p
                WHERE p.arxiv_id IS NOT NULL
                ORDER BY p.id
            """)
        )
        papers = rows.all()

    total = len(papers)
    updated_author = 0
    updated_ap = 0
    for i, (paper_id, arxiv_id) in enumerate(papers):
        try:
            pdf_text = await fetch_pdf_first_page_text(arxiv_id)
            if not pdf_text:
                continue

            email_c = extract_confirmed_email(pdf_text)
            all_emails = extract_all_emails(pdf_text)
            seen = set()

            async with async_session() as session:
                author_rows = await session.execute(
                    text("SELECT id, name, email FROM authors WHERE id IN (SELECT author_id FROM author_papers WHERE paper_id = :pid) ORDER BY (SELECT author_order FROM author_papers WHERE author_id = authors.id AND paper_id = :pid)"),
                    {"pid": paper_id},
                )
                author_objs = author_rows.all()

                if email_c:
                    au, ap = await _assign_single(session, paper_id, author_objs, email_c, seen, verified=True)
                    updated_author += au
                    updated_ap += ap

                for email in all_emails:
                    au, ap = await _assign_single(session, paper_id, author_objs, email, seen, verified=False)
                    updated_author += au
                    updated_ap += ap

                await session.commit()
        except Exception as e:
            logger.warning(f"  [{i + 1}/{total}] 失败: {e}")

        if (i + 1) % 50 == 0 or i == total - 1:
            logger.info(f"  进度: {i + 1}/{total} | Author.email: {updated_author} | AuthorPaper: {updated_ap}")

    logger.info(f"完成: Author.email {updated_author} 条, AuthorPaper.author_email {updated_ap} 条")


async def main():
    logger.info("=== 开始回填作者邮箱（PDF 所有邮箱+姓名验证） ===")
    await reextract_emails()
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
