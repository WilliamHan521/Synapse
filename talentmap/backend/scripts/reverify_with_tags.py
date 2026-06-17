"""
批量重新验证所有已验证的 GitHub 候选人，生成 skill_tags。

用法：
  python3 scripts/reverify_with_tags.py                    # 全部重新验证
  python3 scripts/reverify_with_tags.py --limit 10          # 只验证前 10 人
  python3 scripts/reverify_with_tags.py --category "分布式训练框架与并行策略"  # 只验证某个子类
"""
import asyncio
import json
import logging
import argparse
import time
from sqlalchemy import text
from models.base import engine
from services.github_verifier import verify_candidate

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


async def main():
    parser = argparse.ArgumentParser(description="重新验证 GitHub 候选人并生成技能标签")
    parser.add_argument("--limit", type=int, default=None, help="限制处理人数")
    parser.add_argument("--category", type=str, default=None, help="按子类过滤")
    parser.add_argument("--company", type=str, default="", help="目标公司")
    parser.add_argument("--role", type=str, default="", help="目标岗位")
    parser.add_argument("--jd", type=str, default="", help="职位描述")
    args = parser.parse_args()

    sql = """
        SELECT * FROM github_authors
        WHERE llm_verified IS NOT NULL
    """
    params = {}
    if args.category:
        sql += " AND sub_category = :sc"
        params["sc"] = args.category
    sql += " ORDER BY last_updated ASC"
    if args.limit:
        sql += f" LIMIT {args.limit}"

    async with engine.begin() as conn:
        rows = (await conn.execute(text(sql), params)).all()

    logger.info(f"共 {len(rows)} 位候选人待重新验证")

    done = 0
    failed = 0
    start = time.time()

    for row in rows:
        candidate = dict(row._mapping)
        existing = candidate.get("skill_tags") or {}

        try:
            logger.info(f"[{done + 1}/{len(rows)}] 验证: {candidate.get('name', '')}")
            result = await verify_candidate(candidate, target_company=args.company, target_role=args.role, jd=args.jd, existing_tags=existing)
            cn = result.get("cn_tags", [])
            en = result.get("en_tags", [])
            skill_tags = {"cn": cn[:10], "en": en[:10]}

            async with engine.begin() as conn:
                await conn.execute(
                    text("UPDATE github_authors SET llm_verified = :v, llm_score = :sc, llm_evaluation = :e, llm_match_reason = :mr, skill_tags = :st, verified_at = NOW(), last_updated = NOW() WHERE id = :id"),
                    {"v": result.get("verified"), "sc": result.get("score"), "e": result.get("evaluation"), "mr": result.get("match_reason"),
                     "st": json.dumps(skill_tags), "id": candidate["id"]},
                )

            done += 1
            logger.info(f"  ✅ {candidate.get('name', '')} — score={result.get('score')}, tags: {len(cn + en)}个")
            elapsed = time.time() - start
            avg = elapsed / done
            remaining = (len(rows) - done) * avg
            logger.info(f"  进度: {done}/{len(rows)} | 已用 {elapsed:.0f}s | 预计剩余 {remaining:.0f}s")

        except Exception as e:
            failed += 1
            logger.error(f"  ❌ {candidate.get('name', '')}: {e}")

    total = time.time() - start
    logger.info(f"完成: {done} 成功, {failed} 失败, 耗时 {total:.0f}s")


if __name__ == "__main__":
    asyncio.run(main())
