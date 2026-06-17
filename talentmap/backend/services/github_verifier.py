import re
import json
import logging
from pathlib import Path
from typing import Optional
from services.llm_service import generate_text

logger = logging.getLogger(__name__)

_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "github_verify_prompt.txt"
if _PROMPT_FILE.exists():
    _RAW_PROMPT = _PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _RAW_PROMPT.split("=== 输入数据 ===")
    GITHUB_VERIFY_SYSTEM_PROMPT = _parts[0].strip()
    _INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    GITHUB_VERIFY_SYSTEM_PROMPT = ""
    _INPUT_TEMPLATE = ""


def _build_candidate_text(candidate: dict, own_repos: Optional[list] = None, contrib_repos: Optional[list] = None) -> str:
    lines = [
        f"姓名：{candidate.get('name', '')}",
        f"GitHub用户名：{candidate.get('github_username', '')}",
    ]
    # 个人主页统计
    followers = candidate.get("followers", 0)
    public_repos = candidate.get("public_repos", 0)
    if followers or public_repos:
        parts = []
        if followers: parts.append(f"{followers} followers")
        if public_repos: parts.append(f"{public_repos} 个公开仓库")
        lines.append(f"GitHub个人主页：{' · '.join(parts)}")

    lines.append(f"公司：{candidate.get('company', '')}")
    lines.append(f"地点：{candidate.get('location', '')}")
    lines.append(f"简介：{candidate.get('bio', '')}")

    # GitHub 账号统计
    commit_cnt = candidate.get("commit_count", 0)
    if commit_cnt:
        lines.append(f"GitHub 总提交数：{commit_cnt}")
    created_at = candidate.get("account_created_at")
    if created_at:
        created_str = created_at.isoformat() if hasattr(created_at, 'isoformat') else str(created_at)
        lines.append(f"GitHub 账号创建时间：{created_str[:10]}")
    repo_cnt = len(candidate.get("repo_names", []))
    if repo_cnt:
        lines.append(f"涉及仓库数：{repo_cnt}")

    # 个人项目
    if own_repos:
        lines.append("\n个人项目（is_own=true）：")
        for r in own_repos[:5]:
            lang = f" ({r.get('language', '')})" if r.get('language') else ""
            topics = r.get("topics", [])
            topics_str = f" topics: {', '.join(topics[:5])}" if topics else ""
            lines.append(f"  - {r['repo_full_name']} ★{r.get('stars', 0)}{lang}{topics_str}")
            if r.get("description"):
                lines.append(f"    描述：{r['description'][:100]}")
            if r.get("recent_commits"):
                lines.append(f"    最近commit：{' | '.join(r['recent_commits'][:2])}")

    # 贡献项目
    if contrib_repos:
        lines.append("\n贡献项目（is_own=false）：")
        for r in contrib_repos[:5]:
            lang = f" ({r.get('language', '')})" if r.get('language') else ""
            topics = r.get("topics", [])
            topics_str = f" topics: {', '.join(topics[:5])}" if topics else ""
            lines.append(f"  - {r['repo_full_name']} ★{r.get('stars', 0)}{lang}{topics_str}")
            if r.get("description"):
                lines.append(f"    描述：{r['description'][:100]}")
            if r.get("recent_commits"):
                lines.append(f"    最近commit：{' | '.join(r['recent_commits'][:2])}")

    # 后备：如果没新表数据，用 candidate.repos JSON（旧字段）
    if not own_repos and not contrib_repos:
        repos = candidate.get("repos", {})
        if isinstance(repos, dict) and repos:
            lines.append("\n贡献仓库：")
            for name, info in repos.items():
                desc = (info.get("description", "") or "")[:100]
                stars = info.get("stars", 0)
                lines.append(f"  - {name} ★{stars} {desc}")

    return "\n".join(lines)


def _parse_response(raw: str) -> dict:
    m = re.search(r'\{[^{}]*"verified"[^{}]*\}', raw, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            score = data.get("score")
            if score is not None:
                score = max(0, min(100, int(score)))
            return {
                "verified": data.get("verified"),
                "score": score,
                "evaluation": data.get("evaluation", ""),
                "match_reason": data.get("match_reason", ""),
                "cn_tags": data.get("cn_tags", []),
                "en_tags": data.get("en_tags", []),
            }
        except (json.JSONDecodeError, ValueError, TypeError):
            pass
    return {"verified": None, "evaluation": "解析失败", "match_reason": ""}


async def _fetch_web_enrichment(candidate: dict) -> str:
    return ""


async def verify_candidate(candidate: dict, target_company: str = "", target_role: str = "", jd: str = "", browser: bool = False, existing_tags: Optional[dict] = None, own_repos: Optional[list] = None, contrib_repos: Optional[list] = None) -> dict:
    if not GITHUB_VERIFY_SYSTEM_PROMPT:
        logger.warning("github_verify_prompt.txt not found, skipping LLM verification")
        return {"verified": None, "evaluation": "提示词文件缺失", "match_reason": ""}

    candidate_text = _build_candidate_text(candidate, own_repos=own_repos, contrib_repos=contrib_repos)
    user_prompt = _INPUT_TEMPLATE.replace("{{targetCompany}}", target_company or "未提供")
    user_prompt = user_prompt.replace("{{targetRole}}", target_role or "未提供")
    user_prompt = user_prompt.replace("{{jd}}", jd or "未提供")
    user_prompt = user_prompt.replace("{{candidate_data}}", candidate_text)

    tags_str = ""
    if existing_tags:
        cn = existing_tags.get("cn", [])
        en = existing_tags.get("en", [])
        all_tags = cn + en
        if all_tags:
            tags_str = "、" .join(all_tags)
    user_prompt = user_prompt.replace("{{existing_tags}}", tags_str)

    if browser:
        web_info = await _fetch_web_enrichment(candidate)
        if web_info:
            user_prompt += "\n\n### 网页补充信息\n" + web_info

    name = candidate.get("name", "")
    logger.info(f"{'='*60}")
    logger.info(f"验证人选: {name}")
    logger.info(f"{'='*60}")
    logger.info(f"【系统提示词】\n{GITHUB_VERIFY_SYSTEM_PROMPT}")
    logger.info(f"【用户输入】\n{user_prompt}")

    try:
        raw = await generate_text(GITHUB_VERIFY_SYSTEM_PROMPT, user_prompt)
        logger.info(f"【LLM 响应】\n{raw}")
        result = _parse_response(raw)
        logger.info(f"【解析结果】verified={result.get('verified')}, score={result.get('score')}, match_reason={result.get('match_reason')}")
        return result
    except Exception as e:
        logger.error(f"LLM verify failed for {name}: {e}")
        return {"verified": None, "evaluation": "LLM 调用失败", "match_reason": ""}
