# 论文候选人 LLM 验证功能 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为论文候选人添加 LLM 智能验证功能，包括数据模型增强、搜索优化、验证管道、前端展示

**Architecture:**
- 数据层：Authors/Papers 表新增字段，S2/arXiv 数据源扩展吸入更多维度
- 搜索层：增强 candidate_embeddings 的 summary_text 构建，纳入多论文+学术指标
- 验证层：新增 paper_verifier.py（对标 github_verifier.py），通过 LLM 评估候选人-JD 匹配度
- 展示层：改造 CandidateCard，新增验证结果横幅、技能标签、验证按钮

**Tech Stack:** FastAPI + SQLAlchemy + PostgreSQL/pgvector + LLM(opencode/OpenAI) + Next.js 14

---

### Task 1: Authors 表新增字段

**Files:**
- Modify: `talentmap/backend/models/database.py:25-41`
- Test: `talentmap/backend/tests/test_models.py`

- [ ] **Step 1: 在 Author 模型中追加字段**

```python
class Author(Base):
    __tablename__ = "authors"
    # ... 现有字段不变 ...
    
    # 新增数据源字段
    affiliations = Column(ARRAY(Text), default=[])
    homepage_url = Column(Text, nullable=True)
    
    # 新增 LLM 验证字段
    llm_verified = Column(Boolean, nullable=True, default=None)
    llm_evaluation = Column(Text, nullable=True)
    llm_match_reason = Column(Text, nullable=True)
    llm_score = Column(Integer, nullable=True)
    skill_tags = Column(JSON, default={})
    verified_at = Column(DateTime(timezone=True), nullable=True)
```

- [ ] **Step 2: 生成迁移 SQL**

```sql
ALTER TABLE authors ADD COLUMN IF NOT EXISTS affiliations TEXT[] DEFAULT '{}';
ALTER TABLE authors ADD COLUMN IF NOT EXISTS homepage_url TEXT;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS llm_verified BOOLEAN DEFAULT NULL;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS llm_evaluation TEXT;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS llm_match_reason TEXT;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS llm_score INTEGER;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS skill_tags JSONB DEFAULT '{}';
ALTER TABLE authors ADD COLUMN IF NOT EXISTS verified_at TIMESTAMPTZ;
```

- [ ] **Step 3: 运行迁移并验证**

Run: `psql -d talentmap -c "..."` 或通过 db_init.py 执行
Run: `pytest tests/test_models.py::test_author_fields -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add talentmap/backend/models/database.py
git commit -m "feat: add affiliations, homepage and LLM verification fields to authors table"
```

### Task 2: Papers 表新增字段

**Files:**
- Modify: `talentmap/backend/models/database.py:44-59`
- Test: `talentmap/backend/tests/test_models.py`

- [ ] **Step 1: 在 Paper 模型中追加字段**

```python
class Paper(Base):
    __tablename__ = "papers"
    # ... 现有字段不变 ...
    
    publication_types = Column(ARRAY(Text), default=[])
    tldr = Column(Text, nullable=True)
    arxiv_comment = Column(Text, nullable=True)
    arxiv_categories = Column(ARRAY(Text), default=[])
    arxiv_doi = Column(Text, nullable=True)
    published_date = Column(DateTime(timezone=True), nullable=True)
```

- [ ] **Step 2: 生成迁移 SQL**

```sql
ALTER TABLE papers ADD COLUMN IF NOT EXISTS publication_types TEXT[] DEFAULT '{}';
ALTER TABLE papers ADD COLUMN IF NOT EXISTS tldr TEXT;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS arxiv_comment TEXT;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS arxiv_categories TEXT[] DEFAULT '{}';
ALTER TABLE papers ADD COLUMN IF NOT EXISTS arxiv_doi TEXT;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS published_date TIMESTAMPTZ;
```

- [ ] **Step 3: 运行迁移并验证**

Run: `pytest tests/test_models.py::test_paper_fields -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add talentmap/backend/models/database.py
git commit -m "feat: add publication_types, tldr and arxiv fields to papers table"
```

### Task 3: S2 API 字段扩展

**Files:**
- Modify: `talentmap/backend/services/s2_client.py:36-63`

- [ ] **Step 1: 扩展 search_papers 的 fields 参数**

```python
# 改为
params = {
    "fields": "paperId,title,abstract,year,authors.authorId,authors.name,authors.affiliations,externalIds,citationCount,venue,fieldsOfStudy,publicationTypes,openAccessPdf,tldr"
}
```

- [ ] **Step 2: 运行测试验证**

Run: `pytest tests/test_s2_client.py -v`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add talentmap/backend/services/s2_client.py
git commit -m "feat: expand S2 search fields to include author affiliations and tldr"
```

### Task 4: arXiv XML 解析扩展

**Files:**
- Modify: `talentmap/backend/services/arxiv_client.py:20-37`
- Test: `talentmap/backend/tests/test_arxiv_client.py`

- [ ] **Step 1: 扩展 _parse_arxiv_xml() 提取新增字段**

```python
def _parse_arxiv_xml(xml_text: str) -> list[dict]:
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(xml_text)
    results = []
    for entry in root.findall("atom:entry", ns):
        arxiv_id = entry.find("atom:id", ns).text.split("/")[-1]
        title = entry.find("atom:title", ns).text.strip().replace("\n", " ")
        summary = entry.find("atom:summary", ns).text.strip().replace("\n", " ") if entry.find("atom:summary", ns) is not None else ""
        authors = [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns)]
        pdf_links = [lnk.get("href") for lnk in entry.findall("atom:link", ns) if lnk.get("title") == "pdf"]
        
        comment_el = entry.find("arxiv:comment", ns)
        comment = comment_el.text.strip() if comment_el is not None else None
        
        categories = [cat.get("term") for cat in entry.findall("atom:category", ns)]
        
        doi_el = entry.find("arxiv:doi", ns)
        doi = doi_el.text.strip() if doi_el is not None else None
        
        published_el = entry.find("atom:published", ns)
        published = published_el.text.strip() if published_el is not None else None
        
        results.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": summary,
            "authors": authors,
            "pdf_url": pdf_links[0] if pdf_links else None,
            "arxiv_comment": comment,
            "arxiv_categories": categories,
            "arxiv_doi": doi,
            "published_date": published,
        })
    return results
```

- [ ] **Step 2: 编写测试**

```python
# tests/test_arxiv_client.py 新增
def test_parse_arxiv_xml_with_extra_fields():
    xml = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2401.00001</id>
        <title>Test Paper Title</title>
        <summary>This is a test abstract</summary>
        <author><name>John Doe</name></author>
        <arxiv:comment>Accepted to CVPR 2024, 8 pages</arxiv:comment>
        <category term="cs.CV"/>
        <arxiv:doi>10.1234/test</arxiv:doi>
        <published>2024-01-15T18:30:00Z</published>
      </entry>
    </feed>"""
    results = _parse_arxiv_xml(xml)
    assert len(results) == 1
    assert results[0]["arxiv_comment"] == "Accepted to CVPR 2024, 8 pages"
    assert results[0]["arxiv_categories"] == ["cs.CV"]
    assert results[0]["arxiv_doi"] == "10.1234/test"
    assert results[0]["published_date"] == "2024-01-15T18:30:00Z"
```

- [ ] **Step 3: 运行测试验证**

Run: `pytest tests/test_arxiv_client.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add talentmap/backend/services/arxiv_client.py tests/test_arxiv_client.py
git commit -m "feat: extend arXiv parser to extract comment, categories, doi, published_date"
```

### Task 5: 入库逻辑更新（ingestion.py）

**Files:**
- Modify: `talentmap/backend/services/ingestion.py`

- [ ] **Step 1: 更新 ingest_paper() 写入新增字段**

```python
async def ingest_paper(session: AsyncSession, paper_data: dict, skip_embedding: bool = False) -> Optional[Paper]:
    # ... dedup 逻辑不变 ...
    # 若有 arXiv 数据传入，也读取
    paper = Paper(
        # ... 现有字段不变 ...
        publication_types=paper_data.get("publicationTypes", []),
        tldr=paper_data.get("tldr", ""),
        arxiv_comment=paper_data.get("arxiv_comment"),
        arxiv_categories=paper_data.get("arxiv_categories", []),
        arxiv_doi=paper_data.get("arxiv_doi"),
        published_date=paper_data.get("published_date"),
    )
    # ... embedding 逻辑不变 ...
```

- [ ] **Step 2: 更新 ingest_author() — 写入新增字段 + 修复计数逻辑**

```python
async def ingest_author(session: AsyncSession, author_data: dict, paper_id: uuid.UUID, author_order: int = 0) -> tuple[Optional[Author], bool]:
    # ... 查找逻辑不变 ...
    if not author:
        author = Author(
            # ... 现有字段不变 ...
            affiliations=author_data.get("affiliations", []),
            homepage_url=author_data.get("homepage", ""),
        )
    else:
        # 已有 author，更新计数（修复计数逻辑）
        s2_citations = author_data.get("citationCount")
        s2_h_index = author_data.get("hIndex")
        if s2_citations is not None:
            author.citation_count = max(author.citation_count or 0, s2_citations)
        if s2_h_index is not None:
            author.h_index = max(author.h_index or 0, s2_h_index)
        # 补充 affiliations（如有新机构）
        new_affils = author_data.get("affiliations", [])
        if new_affils:
            existing = set(author.affiliations or [])
            for a in new_affils:
                if a not in existing:
                    author.affiliations = (author.affiliations or []) + [a]
                    existing.add(a)
    
    # ... AuthorPaper 链接逻辑不变 ...
    # 更新 paper_count
    count_result = await session.execute(
        select(sa_func.count(AuthorPaper.paper_id)).where(AuthorPaper.author_id == author.id)
    )
    author.paper_count = count_result.scalar() or 0
    return author, is_new
```

- [ ] **Step 3: 运行测试验证**

Run: `pytest tests/test_ingestion.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add talentmap/backend/services/ingestion.py
git commit -m "feat: update ingestion to save new fields and fix counting update logic"
```

### Task 6: 搜索逻辑优化（增强 summary_text）

**Files:**
- Modify: `talentmap/backend/api/academic_search.py`
- Modify: `talentmap/backend/api/crawl.py`

- [ ] **Step 1: 增强 _build_summary_text() 为多论文+学术指标**

```python
# 放到通用的工具函数中（可在 academic_search.py 或 search_service.py）
def _build_summary_text(name: str, author, papers: list) -> str:
    parts = [
        f"Name: {name}",
        f"Affiliations: {author.affiliations or []}",
        f"h-index: {author.h_index or 0} | Citations: {author.citation_count or 0} | Papers: {author.paper_count or 0}",
        f"Topics: {author.keywords or []}",
    ]
    for p in papers[:5]:
        title = (p.title or "")[:200]
        venue = (p.venue or "")[:80]
        abstract = (p.abstract or "")[:300]
        parts.append(f"Paper: \"{title}\" — {venue} ({p.year or ''}), cites: {p.citation_count or 0}")
        if abstract:
            parts.append(f"Abstract: {abstract}")
    return "\n".join(parts)[:8000]
```

- [ ] **Step 2: 更新 academic_search.py 中 candidate_embeddings 写入处**

```python
# 查询该 author 的所有已入库论文
from models.database import Paper as PaperModel, AuthorPaper
from sqlalchemy import select

papers_for_author = (await session.execute(
    select(PaperModel).join(AuthorPaper).where(AuthorPaper.author_id == author_obj.id)
    .order_by(PaperModel.citation_count.desc()).limit(5)
)).scalars().all()

summary = _build_summary_text(auth.get("name", ""), author_obj, papers_for_author)
```

- [ ] **Step 3: 更新 crawl.py 中对应的候选模板写入位置**（两处：S2 source 和 arXiv source）

- [ ] **Step 4: 运行测试验证**

Run: `pytest tests/test_api_search.py tests/test_api_crawl.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add talentmap/backend/api/academic_search.py talentmap/backend/api/crawl.py
git commit -m "feat: enhance candidate summary_text with multi-paper + academic metrics"
```

### Task 7: 编写 paper_verify_prompt.txt

**Files:**
- Create: `talentmap/prompts/paper_verify_prompt.txt`

- [ ] **Step 1: 创建论文候选人验证提示词**

内容如下（写入 prompts/paper_verify_prompt.txt）：

```
B - Background
你是一个运行在自动化人才寻访系统中的核心评估引擎。系统会从学术论文数据中提取候选人的以下信息供你评估：
1. 基本信息：姓名、所属机构、个人主页
2. 学术统计：h-index、总引用数、论文总数
3. 技术标签：候选人的研究方向与技能标签
4. 来源论文：系统回挖到该候选人的那篇论文（标题、会议/期刊、摘要、引用数）
5. 代表论文：候选人的 TOP 10 论文列表（标题、会议/期刊、引用数）

你需要精准判断该候选人是否符合指定的【目标公司与职位 JD】要求。

R - Role
你是一位拥有 10 年硅谷与国内头部科技大厂（涵盖 AI、互联网、芯片等硬核科技领域）寻访经验的顶级技术猎头。你极度懂行，善于从论文发表记录中发现候选人的技术潜力。你坚决抵制 AI 幻觉，评估绝对基于提供的文本证据。你的核心原则是：保持极度的开放与包容（尽量通过原则）。只要候选人的研究方向与职位 JD 存在一定交集，就尽量给予及格分（60分）并纳入人才库。宁可多发邮件触达，绝不漏掉任何一个潜在的合适人选。

O - Objectives
1. 深度分析候选人的学术发表记录，判断其研究方向与【目标职位 JD】的匹配度，并给出一个 0-100 的匹配分数。
2. 提取候选人基础信息，并输出结构化的 JSON 评估报告。
3. 给出 200 字以内的专业评价，并明确指出符合或不符合的具体证据（引用论文标题）。
4. 提取并动态更新候选人的核心技能标签（中英文双语），按权重排序，赋能底层检索系统。

K - Key Results
你必须严格返回一个 JSON 对象，绝对不要包含任何 Markdown 格式（如 ```json 标签）或多余的问候语。JSON 结构如下：
{
  "score": 85,
  "verified": true/false,
  "match_reason": "判断其打分及符合/不符合 JD 的具体证据（50字以内，引用论文标题）",
  "evaluation": "综合技术评价，结合其学术方向与 JD 要求的契合度进行点评（200字以内）",
  "cn_tags": ["中文标签1", "中文标签2"],
  "en_tags": ["English Tag 1", "English Tag 2"]
}

E - Execution
请严格遵循以下工作流和判定规则：

1. 【信息降级与深度挖掘机制】：
   - 优先基于候选人的学术发表记录（论文标题、会议/期刊档次、引用数）进行判断。
   - 如果信息极少（例如只有一篇论文且摘要为空），请客观在 evaluation 中注明"信息不足以判断"，不要自己编造信息。

2. 【score >= 60 且 verified = true 的包容性条件】（尽量通过原则）：
   - 技能交集：只要候选人的论文标题、研究方向与【目标职位 JD】的核心要求有部分重合，即使不完全匹配 JD 的所有细节，也必须打 60 分及以上，并判定 verified 为 true。
   - 加分项（提分至 80 分以上）：候选人论文发表在顶级会议/期刊（如 CVPR、NeurIPS、ICML、SIGGRAPH 等），或者在该领域有高引用论文，请给予高分并在评价中高度肯定。

3. 【score < 60 且 verified = false 的条件】：
   - 跨行壁垒：候选人的研究方向与【目标职位 JD】存在不可调和的鸿沟，毫无交集。
   - 毫无相关证据：所有提供的论文标题和摘要中，完全找不到任何与目标 JD 相关的关键词。

4. 【拒绝幻觉与评价规范】：
   - `match_reason` 必须引用具体论文标题与 JD 进行对比。
   - `evaluation` 必须像资深技术面试官的评语，客观、犀利。

5. 【动态技能打标规范】：
   - 提取候选人的核心技术标签，中英文各尽量生成 8-10 个（按专业深度和相关度权重从高到低排序）。
   - 标签必须是纯粹的硬技能、框架、算法或宏观技术领域。绝对禁止将公司名、机构名、泛泛之词作为标签输出。
   - 宁缺毋滥：如果候选人核心技能只有 5 个，就只输出 5 个，绝不能为了凑满 10 个而捏造幻觉。

=== 输入数据 ===
目标公司（可选）：{{targetCompany}}
目标职位：{{targetRole}}
职位 JD：{{jd}}
已有技能标签（可选）：{{existing_tags}}
候选人数据：
{{candidate_data}}

注：候选人数据由系统自动组装，包括学术统计、来源论文摘要、代表论文列表。
```

- [ ] **Step 2: Commit**

```bash
git add talentmap/prompts/paper_verify_prompt.txt
git commit -m "feat: add paper verify prompt template"
```

### Task 8: 实现 paper_verifier.py

**Files:**
- Create: `talentmap/backend/services/paper_verifier.py`
- Test: `talentmap/backend/tests/test_paper_verifier.py`

- [ ] **Step 1: 实现验证核心逻辑**

```python
# paper_verifier.py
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

    logger.info(f"验证人选: {author.name}")
    try:
        raw = await generate_text(PAPER_VERIFY_SYSTEM_PROMPT, user_prompt)
        result = _parse_response(raw)
        logger.info(f"结果: verified={result.get('verified')}, score={result.get('score')}")
        return result
    except Exception as e:
        logger.error(f"LLM verify failed for {author.name}: {e}")
        return {"verified": None, "evaluation": "LLM 调用失败", "match_reason": ""}
```

- [ ] **Step 2: 编写测试**

```python
# tests/test_paper_verifier.py
import pytest
from unittest.mock import AsyncMock, patch
from services.paper_verifier import _parse_response, verify_paper_candidate


def test_parse_response_valid():
    raw = '{"score": 85, "verified": true, "match_reason": "match", "evaluation": "good", "cn_tags": ["AI"], "en_tags": ["AI"]}'
    result = _parse_response(raw)
    assert result["verified"] is True
    assert result["score"] == 85
    assert result["cn_tags"] == ["AI"]


def test_parse_response_invalid():
    raw = "not json"
    result = _parse_response(raw)
    assert result["verified"] is None
    assert result["evaluation"] == "解析失败"


def test_parse_response_score_clamp():
    raw = '{"score": 150, "verified": true}'
    result = _parse_response(raw)
    assert result["score"] == 100


@pytest.mark.asyncio
async def test_verify_paper_candidate_no_prompt():
    with patch("services.paper_verifier.PAPER_VERIFY_SYSTEM_PROMPT", ""):
        result = await verify_paper_candidate(None, None)
        assert result["verified"] is None
        assert "提示词文件缺失" in result["evaluation"]
```

- [ ] **Step 3: 运行测试验证**

Run: `pytest tests/test_paper_verifier.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add talentmap/backend/services/paper_verifier.py tests/test_paper_verifier.py
git commit -m "feat: implement paper candidate LLM verifier"
```

### Task 9: 实现 verify_paper.py API

**Files:**
- Create: `talentmap/backend/api/verify_paper.py`
- Modify: `talentmap/backend/main.py`

- [ ] **Step 1: 实现 API 端点**

```python
# verify_paper.py
import uuid
import json
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import select, text
from models.base import async_session
from models.database import Author
from services.paper_verifier import verify_paper_candidate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/paper", tags=["paper-verify"])


class PaperVerifyOneRequest(BaseModel):
    author_id: str
    target_company: str = ""
    target_role: str = ""
    jd: str = ""


@router.post("/verify-one")
async def verify_paper_one(req: PaperVerifyOneRequest):
    async with async_session() as session:
        result = await session.execute(
            select(Author).where(Author.id == req.author_id)
        )
        author = result.scalar_one_or_none()
        if not author:
            raise HTTPException(status_code=404, detail="Author not found")

        existing_tags = getattr(author, "skill_tags", None)
        result = await verify_paper_candidate(
            session, author,
            target_company=req.target_company,
            target_role=req.target_role,
            jd=req.jd,
            existing_tags=existing_tags,
        )

        if result.get("verified") is not None:
            await session.execute(
                text("""
                    UPDATE authors SET
                        llm_verified = :v,
                        llm_score = :s,
                        llm_evaluation = :e,
                        llm_match_reason = :m,
                        skill_tags = :t::json,
                        verified_at = :now
                    WHERE id = :id
                """),
                {
                    "v": result["verified"],
                    "s": result.get("score"),
                    "e": result.get("evaluation", ""),
                    "m": result.get("match_reason", ""),
                    "t": json.dumps({
                        "cn": result.get("cn_tags", []),
                        "en": result.get("en_tags", []),
                    }),
                    "now": datetime.now(timezone.utc),
                    "id": req.author_id,
                },
            )
            await session.commit()

        return result


class PaperVerifyBatchRequest(BaseModel):
    author_ids: list[str]
    target_company: str = ""
    target_role: str = ""
    jd: str = ""


@router.post("/verify")
async def verify_paper_batch(req: PaperVerifyBatchRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(_process_verify_batch, req.author_ids, req.target_company, req.target_role, req.jd)
    return {"status": "running", "total": len(req.author_ids)}


async def _process_verify_batch(author_ids: list[str], target_company: str, target_role: str, jd: str):
    async with async_session() as session:
        for aid in author_ids:
            try:
                result = await session.execute(select(Author).where(Author.id == aid))
                author = result.scalar_one_or_none()
                if not author:
                    continue
                existing_tags = getattr(author, "skill_tags", None)
                vr = await verify_paper_candidate(session, author, target_company, target_role, jd, existing_tags)
                if vr.get("verified") is not None:
                    await session.execute(
                        text("""
                            UPDATE authors SET
                                llm_verified = :v, llm_score = :s,
                                llm_evaluation = :e, llm_match_reason = :m,
                                skill_tags = :t::json, verified_at = :now
                            WHERE id = :id
                        """),
                        {
                            "v": vr["verified"], "s": vr.get("score"),
                            "e": vr.get("evaluation", ""), "m": vr.get("match_reason", ""),
                            "t": json.dumps({"cn": vr.get("cn_tags", []), "en": vr.get("en_tags", [])}),
                            "now": datetime.now(timezone.utc), "id": aid,
                        },
                    )
                await session.commit()
            except Exception as e:
                logger.error(f"Batch verify failed for {aid}: {e}")
                await session.rollback()
```

- [ ] **Step 2: 在 main.py 中注册路由**

```python
# main.py
from api.verify_paper import router as verify_paper_router
app.include_router(verify_paper_router)
```

- [ ] **Step 3: Commit**

```bash
git add talentmap/backend/api/verify_paper.py talentmap/backend/main.py
git commit -m "feat: add paper candidate LLM verification API endpoints"
```

### Task 10: 前端 CandidateCard 改造

**Files:**
- Modify: `talentmap/frontend/components/CandidateCard.tsx`
- Modify: `talentmap/frontend/lib/types.ts`
- Modify: `talentmap/frontend/app/page.tsx`

- [ ] **Step 1: 扩展 Candidate 类型**

```typescript
// types.ts 更新 Candidate 接口
export interface Candidate {
  id: string;
  name: string;
  affiliation: string;
  email: string;
  topics: string[];
  paper_count: number;
  citation_count: number;
  h_index: number | null;
  has_email: boolean;
  email_status: "available" | "inferred" | "missing" | "found";
  email_verified: boolean;
  inferred_company: string;
  recent_papers?: {
    title: string;
    year: number;
    venue: string;
    url?: string;
    citation_count?: number;
    abstract?: string;
  }[];
  // 新增 LLM 验证字段
  llm_verified?: boolean | null;
  llm_score?: number | null;
  llm_evaluation?: string;
  llm_match_reason?: string;
  skill_tags?: { cn?: string[]; en?: string[] };
}

// 新增验证相关接口
export interface PaperVerifyResult {
  verified: boolean | null;
  score?: number | null;
  match_reason: string;
  evaluation: string;
  cn_tags?: string[];
  en_tags?: string[];
}
```

- [ ] **Step 2: 扩展 CandidateCard 接口**

```tsx
// CandidateCard.tsx 新增 props
interface CandidateCardProps {
  // ... 现有 props ...
  onVerify?: (id: string) => void;   // 新增
  verifying?: boolean;               // 新增
}
```

- [ ] **Step 3: 改造 CandidateCard 内容**（关键变更点）

```tsx
// 1. 指标行改为中文
<div className="mt-2 flex gap-4 text-sm text-gray-500">
  <span>📄 论文: {candidate.paper_count}</span>
  <span>📊 引用: {candidate.citation_count}</span>
  {candidate.h_index != null && <span>🏆 h指数: {candidate.h_index}</span>}
  <span className={candidate.has_email ? "text-green-600" : "text-orange-500"}>
    {candidate.has_email ? "✅ 有邮箱" : "❌ 邮箱缺失"}
  </span>
</div>

{/* 2. LLM 验证结果 */}
{!verifying && candidate.llm_verified === true && (
  <div className="rounded bg-green-50 border border-green-200 px-2.5 py-1.5 text-xs mt-2">
    <span className="text-green-700 font-medium">✅ AI 验证通过 · 匹配度 {candidate.llm_score ?? "?"}/100</span>
    {candidate.llm_match_reason && <p className="text-green-600 mt-0.5">{candidate.llm_match_reason}</p>}
    {candidate.llm_evaluation && <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>}
  </div>
)}
{!verifying && candidate.llm_verified === false && (
  <div className="rounded bg-yellow-50 border border-yellow-200 px-2.5 py-1.5 text-xs mt-2">
    <span className="text-yellow-700 font-medium">⚠️ AI 验证未通过 · 匹配度 {candidate.llm_score ?? "?"}/100</span>
    {candidate.llm_match_reason && <p className="text-yellow-600 mt-0.5">{candidate.llm_match_reason}</p>}
    {candidate.llm_evaluation && <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>}
  </div>
)}

{/* 3. 技能标签 */}
{candidate.skill_tags?.en?.length > 0 && (
  <div className="flex flex-wrap gap-1 mt-2">
    {candidate.skill_tags.en.map(tag => (
      <span key={tag} className="rounded bg-blue-50 text-blue-700 text-xs px-2 py-0.5 border border-blue-100">{tag}</span>
    ))}
  </div>
)}
{candidate.skill_tags?.cn?.length > 0 && (
  <div className="flex flex-wrap gap-1">
    {candidate.skill_tags.cn.map(tag => (
      <span key={tag} className="rounded bg-purple-50 text-purple-700 text-xs px-2 py-0.5 border border-purple-100">{tag}</span>
    ))}
  </div>
)}

{/* 4. 论文列表增强 - 显示引用数和摘要 */}
{candidate.recent_papers && candidate.recent_papers.length > 0 && (
  <div className="mt-2 border-t pt-2 space-y-1">
    <p className="text-xs text-gray-400">📄 代表作（共{candidate.paper_count}篇，展示前3篇）</p>
    {candidate.recent_papers.slice(0, 3).map((p, i) => (
      <div key={i} className="text-sm">
        <a href={p.url || "#"} target="_blank" className="text-blue-600 hover:underline truncate block">{p.title}</a>
        <span className="text-gray-500 text-xs">{p.venue} ({p.year}) · 引用: {p.citation_count ?? "?"}</span>
        {p.abstract && <p className="text-gray-400 text-xs truncate mt-0.5">{p.abstract.slice(0, 100)}</p>}
      </div>
    ))}
  </div>
)}

{/* 5. 验证按钮 */}
{onVerify && (
  <button onClick={() => onVerify(candidate.id)} disabled={verifying}
    className="rounded bg-purple-500 px-3 py-1 text-xs text-white hover:bg-purple-600 disabled:opacity-50">
    {verifying ? "..." : "🧪 验证"}
  </button>
)}
```

- [ ] **Step 4: 主页面接入验证 API**

```tsx
// page.tsx 中新增
const [verifyingId, setVerifyingId] = useState<string | null>(null);

const handlePaperVerify = async (candidateId: string) => {
  setVerifyingId(candidateId);
  try {
    const res = await fetch("/api/paper/verify-one", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        author_id: candidateId,
        target_company: currentJob?.company || "",
        target_role: currentJob?.role || "",
        jd: currentJob?.jd || "",
      }),
    });
    const data = await res.json();
    setResults(prev => prev.map(c =>
      c.id === candidateId
        ? {
            ...c,
            llm_verified: data.verified,
            llm_score: data.score,
            llm_evaluation: data.evaluation,
            llm_match_reason: data.match_reason,
            skill_tags: { cn: data.cn_tags || [], en: data.en_tags || [] },
          }
        : c
    ));
  } finally {
    setVerifyingId(null);
  }
};

// 传入 CandidateCard
<CandidateCard
  key={c.id}
  candidate={c}
  // ...
  onVerify={handlePaperVerify}
  verifying={verifyingId === c.id}
/>
```

- [ ] **Step 5: 验证前端编译**

Run: `cd talentmap/frontend && npm run build`
Expected: Build succeeds

- [ ] **Step 6: Commit**

```bash
git add talentmap/frontend/lib/types.ts talentmap/frontend/components/CandidateCard.tsx talentmap/frontend/app/page.tsx
git commit -m "feat: redesign CandidateCard with LLM verification, skill tags, enhanced papers display"
```

---

## 执行选项

计划完成。两个执行选项：

**1. Subagent-Driven（推荐）** — 每个 Task 派生子 agent 执行，Task 之间 review，快速迭代

**2. Inline Execution** — 在当前会话中顺序执行，批量处理带检查点
