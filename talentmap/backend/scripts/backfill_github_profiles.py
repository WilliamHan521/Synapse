"""
回填脚本：为已爬取的 GitHub 候选人补充完整数据到新表

四步策略（执行顺序重要）：
  1. 补仓库数据  → 调 API 获取旧仓库的 language/topics/fork/pushed_at
  2. 建关联关系  → 从旧 repos JSON 建立 github_author_repos（依赖步骤 1）
  3. Profile     → 调 get_user_profile 补 followers/company/bio 等
  4. 个人仓库    → 调 get_user_repos 补个人项目到新表
"""

import asyncio
import json
import logging
import time
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from sqlalchemy import text
from models.base import engine
from services.github_client import get_user_profile, get_user_repos, GITHUB_API_BASE, _headers
from services.rate_limiter import RateLimiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

RATE_LIMITER = RateLimiter(calls=2, period=1.0)


def _parse_dt(s):
    if not s:
        return None
    return datetime.fromisoformat(s.rstrip("Z")).replace(tzinfo=timezone.utc)


async def get_repo(owner: str, name: str) -> Optional[dict]:
    url = f"{GITHUB_API_BASE}/repos/{owner}/{name}"
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
        resp = await client.get(url, headers=_headers())
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def step1_fill_missing_repos() -> int:
    """步骤1：补全缺失仓库的完整信息（language/topics/fork/pushed_at）"""
    logger.info("=" * 60)
    logger.info("步骤1: 补全缺失仓库数据")
    logger.info("=" * 60)

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT DISTINCT jsonb_object_keys(repos::jsonb) AS rname
            FROM github_authors
            WHERE repos IS NOT NULL AND repos::text != '{}'
            EXCEPT
            SELECT repo_full_name FROM github_repos
        """))).all()

    if not rows:
        logger.info("无缺失仓库，跳过")
        return 0

    logger.info(f"需要补全的仓库: {len(rows)} 个")
    for row in rows:
        logger.info(f"  - {row[0]}")

    success = 0
    for row in rows:
        rname = row[0]
        parts = rname.split("/", 1)
        if len(parts) != 2:
            logger.warning(f"  跳过非法仓库名: {rname}")
            continue
        owner, name = parts
        await RATE_LIMITER.acquire()
        try:
            repo = await get_repo(owner, name)
            if not repo:
                logger.warning(f"  仓库不存在（可能已删除/私有）: {rname}")
                async with engine.begin() as conn:
                    await conn.execute(text("""
                        INSERT INTO github_repos (repo_full_name, name, owner, description, stars, html_url)
                        VALUES (:rn, :n, :o, :d, :s, :u)
                        ON CONFLICT (repo_full_name) DO NOTHING
                    """), {
                        "rn": rname, "n": name, "o": owner,
                        "d": "", "s": 0, "u": f"https://github.com/{rname}",
                    })
                continue
            async with engine.begin() as conn:
                await conn.execute(text("""
                    INSERT INTO github_repos (repo_full_name, name, owner, description, language, topics, stars, html_url, fork, pushed_at)
                    VALUES (:rn, :n, :o, :d, :l, :tp, :s, :u, :f, :pa)
                    ON CONFLICT (repo_full_name) DO NOTHING
                """), {
                    "rn": rname,
                    "n": repo["name"],
                    "o": repo["owner"]["login"],
                    "d": repo.get("description", ""),
                    "l": repo.get("language"),
                    "tp": repo.get("topics", []),
                    "s": repo.get("stargazers_count", 0),
                    "u": repo["html_url"],
                    "f": repo.get("fork", False),
                    "pa": _parse_dt(repo.get("pushed_at")),
                })
            logger.info(f"  ✅ {rname}: lang={repo.get('language', 'N/A')}, topics={len(repo.get('topics', []))}")
            success += 1
        except Exception as e:
            logger.warning(f"  ❌ {rname}: {e}")

    logger.info(f"步骤1 完成: {success}/{len(rows)} 个仓库补全")
    return success


async def step2_migrate_author_repos() -> int:
    """步骤2：从旧 repos JSON 建立 github_author_repos 关联关系"""
    logger.info("=" * 60)
    logger.info("步骤2: 迁移贡献仓库关联关系")
    logger.info("=" * 60)

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT id, repos, name
            FROM github_authors
            WHERE repos IS NOT NULL AND repos::text != '{}'
            ORDER BY name
        """))).all()

    total = 0
    skipped = 0
    for row in rows:
        repos = dict(row.repos or {})
        for rname, info in repos.items():
            parts = rname.split("/", 1)
            if len(parts) != 2:
                continue
            n, o = parts[1], parts[0]
            try:
                async with engine.begin() as conn:
                    # 确保仓库在 github_repos 中存在（用 JSON 中的旧数据兜底）
                    await conn.execute(text("""
                        INSERT INTO github_repos (repo_full_name, name, owner, description, stars, html_url)
                        VALUES (:rn, :n, :o, :d, :s, :u)
                        ON CONFLICT (repo_full_name) DO NOTHING
                    """), {
                        "rn": rname, "n": n, "o": o,
                        "d": (info.get("description") if isinstance(info, dict) else "") or "",
                        "s": (info.get("stars") if isinstance(info, dict) else 0) or 0,
                        "u": (info.get("html_url") if isinstance(info, dict) else "") or f"https://github.com/{rname}",
                    })
                    await conn.execute(text("""
                        INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count)
                        VALUES (:aid, :rn, FALSE, 0)
                        ON CONFLICT (author_id, repo_full_name) DO NOTHING
                    """), {"aid": row.id, "rn": rname})
                    total += 1
            except Exception:
                skipped += 1

    # 补充：处理 repo_names 中未入库的仓库（早期爬取遗留）
    async with engine.begin() as conn:
        empty_rows = (await conn.execute(text("""
            SELECT DISTINCT ga.id, ga.repo_names, ga.name
            FROM github_authors ga
            WHERE ga.repo_names IS NOT NULL AND array_length(ga.repo_names, 1) > 0
            ORDER BY ga.name
        """))).all()

    for row in empty_rows:
        for repo_name in row.repo_names:
            rname = str(repo_name)
            parts = rname.split("/", 1)
            if len(parts) != 2:
                continue
            owner, name = parts
            try:
                async with engine.begin() as check_conn:
                    existing = (await check_conn.execute(
                        text("SELECT 1 FROM github_repos WHERE repo_full_name = :rn"),
                        {"rn": rname},
                    )).fetchone()
                if not existing:
                    await RATE_LIMITER.acquire()
                    try:
                        repo = await get_repo(owner, name)
                    except Exception:
                        repo = None
                    if repo:
                        async with engine.begin() as ins_conn:
                            await ins_conn.execute(text("""
                                INSERT INTO github_repos (repo_full_name, name, owner, description, language, topics, stars, html_url, fork, pushed_at)
                                VALUES (:rn, :n, :o, :d, :l, :tp, :s, :u, :f, :pa)
                                ON CONFLICT (repo_full_name) DO NOTHING
                            """), {
                                "rn": rname, "n": repo["name"], "o": repo["owner"]["login"],
                                "d": repo.get("description", ""), "l": repo.get("language"),
                                "tp": repo.get("topics", []), "s": repo.get("stargazers_count", 0),
                                "u": repo["html_url"], "f": repo.get("fork", False),
                                "pa": _parse_dt(repo.get("pushed_at")),
                            })
                async with engine.begin() as rel_conn:
                    await rel_conn.execute(text("""
                        INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count)
                        VALUES (:aid, :rn, FALSE, 0)
                        ON CONFLICT (author_id, repo_full_name) DO NOTHING
                    """), {"aid": row.id, "rn": rname})
                total += 1
                logger.info(f"  ✅ {row.name}: {rname}")
            except Exception:
                skipped += 1

    logger.info(f"步骤2 完成: 建立 {total} 条, 跳过 {skipped} 条")
    return total


async def step3_backfill_profiles() -> int:
    """步骤3：回填 profile 字段（followers/company/bio 等）"""
    logger.info("=" * 60)
    logger.info("步骤3: 回填 Profile 数据")
    logger.info("=" * 60)

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT id, github_username, name
            FROM github_authors
            WHERE github_username IS NOT NULL
              AND (followers IS NULL OR followers = 0)
            ORDER BY last_updated ASC
        """))).all()

    if not rows:
        logger.info("无需要回填的候选人，跳过")
        return 0

    logger.info(f"需要回填的候选人: {len(rows)} 人")

    success = 0
    for row in rows:
        await RATE_LIMITER.acquire()
        try:
            profile = await get_user_profile(row.github_username)
            if not profile:
                logger.warning(f"  ⚠️ {row.name or row.github_username}: profile 不存在")
                continue
            async with engine.begin() as conn:
                await conn.execute(text("""
                    UPDATE github_authors SET
                        company = COALESCE(company, :co),
                        blog = COALESCE(blog, :bl),
                        location = COALESCE(location, :loc),
                        bio = COALESCE(bio, :bi),
                        followers = :fol,
                        public_repos = :pr,
                        hireable = :hir,
                        account_created_at = :aca,
                        twitter_username = :tw,
                        raw_data = :rd,
                        last_updated = NOW()
                    WHERE id = :id
                """), {
                    "co": profile.get("company"),
                    "bl": profile.get("blog"),
                    "loc": profile.get("location"),
                    "bi": profile.get("bio"),
                    "fol": profile.get("followers", 0),
                    "pr": profile.get("public_repos", 0),
                    "hir": profile.get("hireable"),
                    "aca": _parse_dt(profile.get("created_at")),
                    "tw": profile.get("twitter_username"),
                    "rd": json.dumps(profile, ensure_ascii=False),
                    "id": row.id,
                })
            success += 1
            if success % 10 == 0:
                logger.info(f"  ... 已回填 {success}/{len(rows)} 人")
        except Exception as e:
            logger.warning(f"  ❌ {row.name or row.github_username}: {e}")

    logger.info(f"步骤3 完成: {success}/{len(rows)} 人")
    return success


async def step4_fetch_personal_repos() -> int:
    """步骤4：爬取个人仓库到 github_repos + github_author_repos (is_own=true)"""
    logger.info("=" * 60)
    logger.info("步骤4: 爬取个人仓库")
    logger.info("=" * 60)

    async with engine.begin() as conn:
        rows = (await conn.execute(text("""
            SELECT id, github_username, name
            FROM github_authors
            WHERE github_username IS NOT NULL
            ORDER BY last_updated ASC
        """))).all()

    logger.info(f"待处理候选人: {len(rows)} 人")

    success = 0
    no_repos = 0
    for row in rows:
        await RATE_LIMITER.acquire()
        try:
            personal_repos = await get_user_repos(row.github_username, max_repos=5)
            if not personal_repos:
                no_repos += 1
                continue
            async with engine.begin() as conn:
                for pr in personal_repos:
                    await conn.execute(text("""
                        INSERT INTO github_repos (repo_full_name, name, owner, description, language, topics, stars, html_url, fork, pushed_at)
                        VALUES (:rn, :n, :o, :d, :l, :tp, :s, :u, :f, :pa)
                        ON CONFLICT (repo_full_name) DO NOTHING
                    """), {
                        "rn": pr["full_name"], "n": pr["name"], "o": pr["owner"],
                        "d": pr["description"], "l": pr["language"],
                        "tp": pr["topics"],                         "s": pr["stars"],
                        "u": pr["html_url"], "f": pr["fork"], "pa": _parse_dt(pr["pushed_at"]),
                    })
                    await conn.execute(text("""
                        INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count)
                        VALUES (:aid, :rn, TRUE, 0)
                        ON CONFLICT (author_id, repo_full_name) DO NOTHING
                    """), {"aid": row.id, "rn": pr["full_name"]})
            success += 1
            if success % 10 == 0:
                logger.info(f"  ... 已处理 {success}/{len(rows)} 人")
        except Exception as e:
            logger.warning(f"  ❌ {row.name or row.github_username}: {e}")

    logger.info(f"步骤4 完成: {success} 人成功, {no_repos} 人无个人仓库")
    return success


async def main():
    start = time.time()
    logger.info("=" * 60)
    logger.info("GitHub 候选人数据全面回填")
    logger.info("=" * 60)

    s1 = await step1_fill_missing_repos()      # 先有仓库
    s2 = await step2_migrate_author_repos()    # 再有关联
    s3 = await step3_backfill_profiles()       # profile 独立
    s4 = await step4_fetch_personal_repos()    # 个人仓库独立

    elapsed = time.time() - start
    logger.info("=" * 60)
    logger.info(f"全部完成! 耗时 {elapsed:.1f}s")
    logger.info(f"  仓库补全: {s1}")
    logger.info(f"  关联关系: {s2}")
    logger.info(f"  Profile:  {s3}")
    logger.info(f"  个人仓库: {s4}")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
