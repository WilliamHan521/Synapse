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


def _build_candidate_text(candidate: dict) -> str:
    lines = [
        f"姓名：{candidate.get('name', '')}",
        f"GitHub用户名：{candidate.get('github_username', '')}",
        f"公司：{candidate.get('company', '')}",
        f"个人网站：{candidate.get('blog', '')}",
        f"地点：{candidate.get('location', '')}",
        f"简介：{candidate.get('bio', '')}",
        "贡献仓库：",
    ]
    repos = candidate.get("repos", {})
    if isinstance(repos, dict):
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
            return {
                "verified": data.get("verified"),
                "evaluation": data.get("evaluation", ""),
                "match_reason": data.get("match_reason", ""),
            }
        except json.JSONDecodeError:
            pass
    return {"verified": None, "evaluation": "解析失败", "match_reason": ""}


async def _fetch_web_enrichment(candidate: dict) -> str:
    return ""


async def verify_candidate(candidate: dict, sub_category: str, browser: bool = False) -> dict:
    if not GITHUB_VERIFY_SYSTEM_PROMPT:
        logger.warning("github_verify_prompt.txt not found, skipping LLM verification")
        return {"verified": None, "evaluation": "提示词文件缺失", "match_reason": ""}

    candidate_text = _build_candidate_text(candidate)
    user_prompt = _INPUT_TEMPLATE.replace("{{sub_category}}", sub_category)
    user_prompt = user_prompt.replace("{{candidate_data}}", candidate_text)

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
        logger.info(f"【解析结果】verified={result.get('verified')}, match_reason={result.get('match_reason')}")
        return result
    except Exception as e:
        logger.error(f"LLM verify failed for {name}: {e}")
        return {"verified": None, "evaluation": "LLM 调用失败", "match_reason": ""}
