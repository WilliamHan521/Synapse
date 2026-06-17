import asyncio
import logging
from typing import Optional
from pathlib import Path
import httpx
from openai import AsyncOpenAI
from config import settings

logger = logging.getLogger(__name__)

_client: Optional[AsyncOpenAI] = None

_opencode_http: Optional[httpx.AsyncClient] = None
_OP_MAX_RETRIES = 2


async def get_opencode_health() -> dict:
    if settings.llm_provider != "opencode":
        return {"status": "disconnected", "provider": settings.llm_provider, "model": settings.llm_model}
    try:
        async with httpx.AsyncClient(timeout=5.0) as cli:
            await cli.get(f"{settings.opencode_url}/health")
        return {"status": "connected", "provider": "opencode", "model": settings.opencode_model}
    except Exception as e:
        return {"status": "disconnected", "error": str(e)}

_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "outreach_prompt.txt"
if _PROMPT_FILE.exists():
    _raw = _PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _raw.split("=== 输入数据 ===")
    OUTREACH_SYSTEM_PROMPT = _parts[0].strip()
    _OUTREACH_INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    OUTREACH_SYSTEM_PROMPT = """你是一位资深技术人才顾问。请基于以下候选人信息，撰写一封中文破冰邮件。

要求：
1. 开头必须是「[姓名] 您好，」
2. 引用候选人一篇论文的核心贡献（基于论文概述）
3. 如提供了公司/岗位/JD，说明候选人与该职位的匹配点
4. 语气像业内同行交流，自然真诚，禁止客套话
5. 字数 200-300 字
6. 结尾邀请轻松交流，不要给压力"""
    _OUTREACH_INPUT_TEMPLATE = ""

_KEYWORD_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "keyword_converter_prompt.txt"
if _KEYWORD_PROMPT_FILE.exists():
    _raw = _KEYWORD_PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _raw.split("=== 用户输入数据 ===")
    KEYWORD_SYSTEM_PROMPT = _parts[0].strip()
    _KEYWORD_INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    KEYWORD_SYSTEM_PROMPT = ""
    _KEYWORD_INPUT_TEMPLATE = ""

_GITHUB_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "github_outreach_prompt.txt"
if _GITHUB_PROMPT_FILE.exists():
    _raw = _GITHUB_PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _raw.split("=== 输入数据 ===")
    GITHUB_OUTREACH_SYSTEM_PROMPT = _parts[0].strip()
    _GITHUB_OUTREACH_INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    GITHUB_OUTREACH_SYSTEM_PROMPT = ""
    _GITHUB_OUTREACH_INPUT_TEMPLATE = ""


def _get_openai_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url
        )
    return _client


async def _generate_via_opencode(system_prompt: str, user_prompt: str) -> Optional[str]:
    global _opencode_http
    provider, model_id = settings.opencode_model.split("/", 1)
    if _opencode_http is None:
        _opencode_http = httpx.AsyncClient(base_url=settings.opencode_url, timeout=180.0)

    session_id = None
    result: Optional[str] = None
    try:
        for attempt in range(_OP_MAX_RETRIES + 1):
            if session_id is None:
                try:
                    session_resp = await _opencode_http.post("/session", json={})
                    session_resp.raise_for_status()
                    session_id = session_resp.json()["id"]
                except Exception as e:
                    logger.error(f"opencode session 创建失败: {e}")
                    if attempt < _OP_MAX_RETRIES:
                        await asyncio.sleep(5 * (2 ** attempt))
                        continue
                    return None

            try:
                msg_resp = await _opencode_http.post(
                    f"/session/{session_id}/message",
                    json={
                        "model": {"providerID": provider, "modelID": model_id},
                        "system": system_prompt,
                        "parts": [{"type": "text", "text": user_prompt}],
                    },
                )
                if msg_resp.status_code == 429:
                    retry_after = int(msg_resp.headers.get("retry-after", 30))
                    logger.warning(f"opencode 429 限速, 等待 {retry_after}s (第 {attempt + 1} 次)")
                    if attempt < _OP_MAX_RETRIES:
                        try:
                            await _opencode_http.delete(f"/session/{session_id}")
                        except Exception:
                            pass
                        session_id = None
                        await asyncio.sleep(retry_after * (2 ** attempt))
                        continue
                    logger.error("opencode 429 超过最大重试次数")
                    return None

                msg_resp.raise_for_status()
                data = msg_resp.json()
                parts = [p.get("text", "") for p in data.get("parts", []) if p.get("type") == "text"]
                result = "".join(parts)
                return result

            except (httpx.ConnectError, httpx.TimeoutException) as e:
                logger.error(f"opencode 连接失败: {e}")
                try:
                    await _opencode_http.delete(f"/session/{session_id}")
                except Exception:
                    pass
                session_id = None
                if attempt < _OP_MAX_RETRIES:
                    backoff = 5 * (2 ** attempt)
                    await asyncio.sleep(backoff)
                    continue
                return None

            except httpx.HTTPStatusError as e:
                logger.error(f"opencode HTTP {e.response.status_code}: {e.response.text[:200]}")
                return None
    finally:
        if session_id:
            try:
                await _opencode_http.delete(f"/session/{session_id}")
            except Exception:
                pass
    return None


async def _generate_via_openai(system_prompt: str, user_prompt: str, model: Optional[str] = None) -> str:
    model = model or settings.llm_model
    client = _get_openai_client()
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.7,
        max_tokens=500,
    )
    return response.choices[0].message.content.strip()


async def generate_text(system_prompt: str, user_prompt: str, model: Optional[str] = None) -> str:
    if settings.llm_provider == "opencode":
        try:
            result = await _generate_via_opencode(system_prompt, user_prompt)
            if result is not None:
                return result.strip()
        except Exception as e:
            logger.warning(f"opencode failed: {type(e).__name__}: {e}")
        return ""
    return await _generate_via_openai(system_prompt, user_prompt, model=model)


async def generate_outreach_letter(
    candidate_name: str,
    institution: str,
    papers: list[dict],
    keywords: str = "",
    paper_count: int = 0,
    citation_count: int = 0,
    h_index: int = 0,
    target_company: str = "",
    target_role: str = "",
    jd: str = "",
) -> str:
    if not OUTREACH_SYSTEM_PROMPT or not _OUTREACH_INPUT_TEMPLATE:
        logger.warning("outreach_prompt.txt not found or missing template section")
        return ""
    papers_str = "\n".join(
        f"- 标题：{p.get('title', '')}"
        f"\n  发表渠道：{p.get('venue', '')} ({p.get('year', '')}年, 引用: {p.get('citation_count', 0)}次)"
        f"\n  论文概述：{p.get('abstract', '')[:300]}"
        for p in papers[:3]
    )
    user_prompt = _OUTREACH_INPUT_TEMPLATE
    user_prompt = user_prompt.replace("{name}", candidate_name)
    user_prompt = user_prompt.replace("{institution}", institution)
    user_prompt = user_prompt.replace("{keywords}", keywords)
    user_prompt = user_prompt.replace("{paper_count}", str(paper_count))
    user_prompt = user_prompt.replace("{citation_count}", str(citation_count))
    user_prompt = user_prompt.replace("{h_index}", str(h_index))
    user_prompt = user_prompt.replace("{papers}", papers_str)
    user_prompt = user_prompt.replace("{target_company}", target_company)
    user_prompt = user_prompt.replace("{target_role}", target_role)
    user_prompt = user_prompt.replace("{jd}", jd)
    logger.info(f"{'='*60}")
    logger.info(f"生成邮件: {candidate_name} (papers)")
    logger.info(f"{'='*60}")
    logger.info(f"【系统提示词】\n{OUTREACH_SYSTEM_PROMPT}")
    logger.info(f"【用户输入】\n{user_prompt}")
    try:
        result = await generate_text(OUTREACH_SYSTEM_PROMPT, user_prompt)
        logger.info(f"【LLM 响应】\n{result[:500]}")
        subject, body = (result.split("\n")[0] if result else ""), result
        logger.info(f"【解析结果】subject={subject[:80]}, body_length={len(body)}")
        return result
    except Exception as e:
        logger.error(f"Generate outreach letter failed for {candidate_name}: {e}")
        return ""


async def generate_search_keywords(
    keyword: str,
    company_name: str = "",
    job_title: str = "",
    job_jd: str = "",
    additional_info: str = "",
) -> str:
    if not KEYWORD_SYSTEM_PROMPT or not _KEYWORD_INPUT_TEMPLATE:
        logger.warning("keyword_converter_prompt.txt not found or missing template section")
        return ""
    user_prompt = _KEYWORD_INPUT_TEMPLATE
    user_prompt = user_prompt.replace("{{keyword}}", keyword)
    user_prompt = user_prompt.replace("{{company_name}}", company_name)
    user_prompt = user_prompt.replace("{{job_title}}", job_title)
    user_prompt = user_prompt.replace("{{job_jd}}", job_jd)
    user_prompt = user_prompt.replace("{{additional_info}}", additional_info)
    logger.info(f"{'='*60}")
    logger.info(f"生成搜索关键词: keyword={keyword}, company={company_name}")
    logger.info(f"{'='*60}")
    logger.info(f"【系统提示词】\n{KEYWORD_SYSTEM_PROMPT}")
    logger.info(f"【用户输入】\n{user_prompt}")
    try:
        result = await generate_text(KEYWORD_SYSTEM_PROMPT, user_prompt)
        logger.info(f"【LLM 响应】\n{result[:500]}")
        return result
    except Exception as e:
        logger.error(f"Generate search keywords failed: {e}")
        return ""


async def generate_github_outreach_letter(
    candidate_name: str,
    github_username: str,
    company: str,
    repos: list[dict],
    location: str = "",
    bio: str = "",
    commit_count: int = 0,
    llm_match_reason: str = "",
    target_company: str = "",
    target_role: str = "",
    jd: str = "",
) -> str:
    if not GITHUB_OUTREACH_SYSTEM_PROMPT or not _GITHUB_OUTREACH_INPUT_TEMPLATE:
        logger.warning("github_outreach_prompt.txt not found or missing template section")
        return ""
    repos_str = "\n".join(
        f"- {r.get('name', '')} ★{r.get('stars', 0)}"
        f"\n  简介: {(r.get('description', '') or '')[:200]}"
        for r in repos[:3]
    )
    user_prompt = _GITHUB_OUTREACH_INPUT_TEMPLATE
    user_prompt = user_prompt.replace("{name}", candidate_name)
    user_prompt = user_prompt.replace("{username}", github_username)
    user_prompt = user_prompt.replace("{company}", company)
    user_prompt = user_prompt.replace("{location}", location)
    user_prompt = user_prompt.replace("{bio}", bio)
    user_prompt = user_prompt.replace("{repos}", repos_str)
    user_prompt = user_prompt.replace("{commit_count}", str(commit_count))
    user_prompt = user_prompt.replace("{llm_match_reason}", llm_match_reason)
    user_prompt = user_prompt.replace("{target_company}", target_company)
    user_prompt = user_prompt.replace("{target_role}", target_role)
    user_prompt = user_prompt.replace("{jd}", jd)
    logger.info(f"{'='*60}")
    logger.info(f"生成邮件: {candidate_name} (github)")
    logger.info(f"{'='*60}")
    logger.info(f"【系统提示词】\n{GITHUB_OUTREACH_SYSTEM_PROMPT}")
    logger.info(f"【用户输入】\n{user_prompt}")
    try:
        result = await generate_text(GITHUB_OUTREACH_SYSTEM_PROMPT, user_prompt)
        logger.info(f"【LLM 响应】\n{result[:500]}")
        subject, body = (result.split("\n")[0] if result else ""), result
        logger.info(f"【解析结果】subject={subject[:80]}, body_length={len(body)}")
        return result
    except Exception as e:
        logger.error(f"Generate github outreach letter failed for {candidate_name}: {e}")
        return ""
