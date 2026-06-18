import re
import json
import logging
from pathlib import Path
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import Author, Paper, AuthorPaper
from services.llm_service import generate_text

logger = logging.getLogger(__name__)

_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "paper_verify_prompt.txt"
if _PROMPT_FILE.exists():
    _RAW_PROMPT = _PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _RAW_PROMPT.split("=== 输入数据 ===")
    PAPER_VERIFY_SYSTEM_PROMPT = _parts[0].strip()
    _INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    PAPER_VERIFY_SYSTEM_PROMPT = ""
    _INPUT_TEMPLATE = ""


async def _build_candidate_text(session: AsyncSession, author: Author) -> str:
    lines = [
        f"姓名：{author.name}",
        f"机构：{', '.join(author.affiliations or [])}",
        f"个人主页：{author.homepage_url or ''}",
        f"h-index：{author.h_index or 0} | 总引用数：{author.citation_count or 0} | 论文数：{author.paper_count or 0}",
        f"技术标签：{author.keywords or []}",
    ]

    result = await session.execute(
        select(Paper)
        .join(AuthorPaper)
        .where(AuthorPaper.author_id == author.id)
        .order_by(Paper.citation_count.desc())
    )
    papers = result.scalars().all()

    if papers:
        source = papers[0]
        lines.append(f"\n[来源论文]")
        lines.append(f"标题：{source.title} — {source.venue or ''}, {source.year or ''}")
        lines.append(f"引用数：{source.citation_count or 0}")
        if source.tldr:
            lines.append(f"TL;DR：{source.tldr}")
        if source.abstract:
            lines.append(f"摘要：{source.abstract[:500]}")

        lines.append(f"\n[代表作 TOP 10]")
        for p in papers[:10]:
            pub_type = f" ({p.publication_types[0]})" if p.publication_types else ""
            lines.append(f"- {p.title} — {p.venue or ''}{pub_type}, {p.year or ''} (引用: {p.citation_count or 0})")

    return "\n".join(lines)


def _extract_string(raw: str, field: str) -> str:
    m = re.search(rf'"{field}"\s*:\s*"', raw, re.DOTALL)
    if not m:
        return ""
    start = m.end()
    for i in range(start, len(raw)):
        if raw[i] == '"' and raw[i+1:i+2].lstrip() in (',', '}', ']', ''):
            return raw[start:i]
    return ""


def _extract_array(raw: str, field: str) -> list:
    m = re.search(rf'"{field}"\s*:\s*\[(.*?)\]', raw, re.DOTALL)
    if not m:
        return []
    items = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
    return items


def _extract_num(raw: str, field: str) -> Optional[int]:
    m = re.search(rf'"{field}"[^:]*:\s*(\d+)', raw, re.DOTALL)
    return int(m.group(1)) if m else None


def _extract_bool(raw: str, field: str) -> Optional[bool]:
    m = re.search(rf'"{field}"[^:]*:\s*(true|false)', raw, re.IGNORECASE | re.DOTALL)
    if m:
        return m.group(1).lower() == "true"
    return None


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

    score = _extract_num(raw, "score")
    verified = _extract_bool(raw, "verified")
    if score is not None:
        score = max(0, min(100, score))
    match_reason = _extract_string(raw, "match_reason")
    evaluation = _extract_string(raw, "evaluation")
    cn_tags = _extract_array(raw, "cn_tags")
    en_tags = _extract_array(raw, "en_tags")

    if score is not None or verified is not None:
        return {
            "verified": verified,
            "score": score,
            "evaluation": evaluation,
            "match_reason": match_reason,
            "cn_tags": cn_tags,
            "en_tags": en_tags,
        }

    return {"verified": None, "evaluation": "解析失败", "match_reason": ""}


async def verify_paper_candidate(session: AsyncSession, author: Author, target_company: str = "", target_role: str = "", jd: str = "", existing_tags: Optional[dict] = None) -> dict:
    if not PAPER_VERIFY_SYSTEM_PROMPT:
        logger.warning("paper_verify_prompt.txt not found, skipping LLM verification")
        return {"verified": None, "evaluation": "提示词文件缺失", "match_reason": ""}

    candidate_text = await _build_candidate_text(session, author)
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

    logger.info(f"{'='*60}")
    logger.info(f"验证人选: {author.name}")
    logger.info(f"{'='*60}")
    logger.info(f"【系统提示词】\n{PAPER_VERIFY_SYSTEM_PROMPT}")
    logger.info(f"【用户输入】\n{user_prompt}")
    try:
        raw = await generate_text(PAPER_VERIFY_SYSTEM_PROMPT, user_prompt)
        logger.info(f"【LLM 响应】\n{raw}")
        result = _parse_response(raw)
        logger.info(f"【解析结果】verified={result.get('verified')}, score={result.get('score')}, match_reason={result.get('match_reason')}")
        return result
    except Exception as e:
        logger.error(f"LLM verify failed for {author.name}: {e}")
        return {"verified": None, "evaluation": "LLM 调用失败", "match_reason": ""}
