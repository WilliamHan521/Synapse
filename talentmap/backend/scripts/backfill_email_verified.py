import sys, asyncio, re
sys.path.insert(0, ".")
from sqlalchemy import text
from models.base import async_session


def email_matches_name(email, author_name):
    local_clean = re.sub(r'[._\-\d]', '', email.split("@")[0].lower())
    return any(part in local_clean for part in author_name.strip().lower().split())


async def main():
    async with async_session() as s:
        rows = await s.execute(text("SELECT id, name, email FROM authors WHERE email IS NOT NULL AND email != ''"))
        authors = rows.all()

    verified = 0
    for author_id, name, email in authors:
        v = email_matches_name(email, name)
        async with async_session() as s:
            await s.execute(text("UPDATE authors SET email_verified = :v WHERE id = :id"), {"v": v, "id": author_id})
            await s.commit()
        if v:
            verified += 1

    print(f"总计: {len(authors)}, 已验证: {verified}, 未验证: {len(authors) - verified}")


asyncio.run(main())
