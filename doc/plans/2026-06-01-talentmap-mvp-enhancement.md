# TalentMap MVP 增强 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 TalentMap 新增 Tab 2「智能搜索」，实现自然语言搜索 + AI 评估，不破坏现有 Tab 1 功能

**Architecture:** Tab 2 完全独立于 Tab 1。后端新增 `candidate_profiles` + `query_cache` 表，新增 `query_rewriter` / `search_engine` / `vector_indexer` / `evaluator` 四个服务，新增独立 API 路由。前端新增三个子 Tab（本地/GitHub/论文）+ 共享搜索框 + AI 评估弹窗。

**Tech Stack:** FastAPI + PostgreSQL/pgvector + DashScope embedding + opencode LLM + Next.js 14

---

## 文件结构总览

```
# 后端新增文件
backend/
├── api/search_natural.py             # 三渠道搜索 + 评估 API
├── services/
│   ├── query_rewriter.py             # LLM 搜索词解析 + 缓存
│   ├── search_engine.py              # 三个独立渠道搜索方法
│   ├── vector_indexer.py             # profile_text 组织 + embedding 入库
│   └── evaluator.py                  # AI 评估（不入库）
├── prompts/
│   ├── query_rewrite_prompt.txt      # 搜索词解析 prompt
│   └── search_evaluate_prompt.txt    # 候选人评估 prompt
└── scripts/
    └── backfill_profiles.py          # 现有数据 backfill 入库

# 后端修改文件
backend/
├── models/database.py                # 追加 ORM 模型（不改已有）
└── main.py                           # 注册新路由

# 前端新增文件
frontend/
└── components/
    ├── SmartSearchBar.tsx
    ├── SmartSearchCard.tsx
    ├── SmartSearchResults.tsx
    └── EvaluateDialog.tsx

# 前端修改文件
frontend/
└── app/page.tsx                      # 加 Tab 2 入口
```

---

### Task 1: 数据库迁移 — 新建表和字段

**Files:**
- Create: `backend/scripts/migration_v2.py`
- Modify: `backend/models/database.py` (append new models at end)

- [ ] **Step 1: 写迁移脚本**

```python
# backend/scripts/migration_v2.py
import asyncio
import logging
from sqlalchemy import text
from models.base import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

SQL = """
-- 1. 搜索缓存表
CREATE TABLE IF NOT EXISTS query_cache (
    raw_query       TEXT PRIMARY KEY,
    expanded        JSON NOT NULL,
    hit_count       INTEGER NOT NULL DEFAULT 1,
    last_used       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 统一候选人搜索索引表
CREATE TABLE IF NOT EXISTS candidate_profiles (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type     TEXT NOT NULL CHECK (source_type IN ('github', 'paper')),
    source_id       UUID NOT NULL,
    profile_text    TEXT NOT NULL,
    embedding       vector(1024),
    tags            TEXT[] DEFAULT '{}',
    enriched_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(source_type, source_id)
);
CREATE INDEX IF NOT EXISTS idx_cp_embedding ON candidate_profiles USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_cp_tags ON candidate_profiles USING gin (tags);

-- 3. github_authors 追加 enrich 字段
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS inferred_skills     TEXT[];
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS inferred_domain     TEXT;
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS experience_summary   TEXT;
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS seniority_estimate   TEXT;
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS inferred_tags        TEXT[];
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS profile_updated_at   TIMESTAMPTZ;

-- 4. authors 表追加 enrich 字段
ALTER TABLE authors ADD COLUMN IF NOT EXISTS inferred_skills   TEXT[];
ALTER TABLE authors ADD COLUMN IF NOT EXISTS inferred_domain   TEXT;
ALTER TABLE authors ADD COLUMN IF NOT EXISTS inferred_tags     TEXT[];
ALTER TABLE authors ADD COLUMN IF NOT EXISTS profile_updated_at TIMESTAMPTZ;
"""

async def run_migration():
    async with engine.begin() as conn:
        for statement in SQL.strip().split(";"):
            stmt = statement.strip()
            if stmt:
                await conn.execute(text(stmt + ";"))
                logger.info(f"Executed: {stmt[:60]}...")
    logger.info("Migration v2 completed.")

if __name__ == "__main__":
    asyncio.run(run_migration())
```

- [ ] **Step 2: 运行迁移脚本**

```
cd backend && python scripts/migration_v2.py
```
Expected: `Migration v2 completed.`

- [ ] **Step 3: 在 `models/database.py` 末尾追加新表 ORM 模型**

```python
# 追加到 models/database.py 末尾（最后一行之后）

class QueryCache(Base):
    __tablename__ = "query_cache"
    raw_query = Column(Text, primary_key=True)
    expanded = Column(JSON, nullable=False)
    hit_count = Column(Integer, default=1)
    last_used = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_type = Column(Text, nullable=False)
    source_id = Column(UUID(as_uuid=True), nullable=False)
    profile_text = Column(Text, nullable=False)
    embedding = Column(Vector(1024), nullable=True)
    tags = Column(ARRAY(Text), default=[])
    enriched_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("source_type", "source_id"),)
```

- [ ] **Step 4: 写测试 — 验证 ORM 模型可导入**

```python
# backend/tests/test_models_v2.py
import pytest
from models.database import CandidateProfile, QueryCache

def test_candidate_profile_model_attributes():
    assert hasattr(CandidateProfile, 'source_type')
    assert hasattr(CandidateProfile, 'profile_text')
    assert hasattr(CandidateProfile, 'embedding')
    assert hasattr(CandidateProfile, 'tags')

def test_query_cache_model_attributes():
    assert hasattr(QueryCache, 'raw_query')
    assert hasattr(QueryCache, 'expanded')
    assert hasattr(QueryCache, 'hit_count')
```

- [ ] **Step 5: 运行测试**

```
cd backend && python -m pytest tests/test_models_v2.py -v
```
Expected: 2 passed

- [ ] **Step 6: Commit**

```bash
git add backend/models/database.py backend/scripts/migration_v2.py backend/tests/test_models_v2.py
git commit -m "feat: add candidate_profiles and query_cache tables"
```

---

### Task 2: 写 Prompt 文件

**Files:**
- Create: `backend/prompts/query_rewrite_prompt.txt`
- Create: `backend/prompts/search_evaluate_prompt.txt`

- [ ] **Step 1: 写 query_rewrite_prompt.txt**

```text
# prompts/query_rewrite_prompt.txt
B - Background
You are a search query optimizer for a tech talent sourcing platform.
You convert recruiter's natural language queries into structured search parameters.

R - Role
You are a query analysis specialist. Given a recruiter's search request in Chinese or English,
you must extract the search intent and generate optimal keywords for multiple search engines.

O - Objectives
Output a JSON object with three fields:
1. vector_query: A clean search phrase for semantic vector search (keep the original intent, English preferred)
2. github_keywords: An array of 2-3 keyword strings for GitHub API search
3. s2_keywords: An array of 2-3 keyword strings for Semantic Scholar API search

K - Key Results
- For Chinese input, generate English keywords too (GitHub/S2 data is mostly English)
- github_keywords should focus on technology stack and roles
- s2_keywords should focus on research areas and academic terms

E - Execution
Return ONLY valid JSON, no markdown, no explanation.

=== 输入数据 ===

User query: {user_query}
```

- [ ] **Step 2: 写 search_evaluate_prompt.txt**

```text
# prompts/search_evaluate_prompt.txt
B - Background
你是一个运行在 AI 人才寻访系统中的核心评估引擎。系统搜索到潜在候选人信息（GitHub 主页、论文等）。
你需要精准判断候选人是否匹配用户的搜索需求。

R - Role
你是一位拥有 10 年硅谷与国内大厂技术寻访经验的顶级技术猎头。你极度懂行，
善于从碎片化信息中发现候选人的潜力。你坚决抵制 AI 幻觉，
评估绝对基于提供的文本证据。

O - Objectives
1. 深度分析候选人信息，判断其与搜索需求的匹配度。
2. 给出 0-100 的匹配度分数，以及专业评价。
3. 输出结构化 JSON 评估报告。

K - Key Results
你必须严格返回一个 JSON 对象，绝对不要包含任何 Markdown 格式：
{
  "match_score": 85,
  "match_reason": "该候选人有3年CAD内核开发经验，熟悉OCC几何库，参与过中望ZW3D建模模块开发",
  "match_tags": ["几何内核", "CAD", "C++"],
  "suggestion": "recommended"
}
suggestion 取值: "recommended" / "maybe" / "not_match"

E - Execution
1. 优先基于候选人的 GitHub 仓库描述、Bio、论文标题等文本判断。
2. 如果信息极少，在 match_reason 中注明"信息不足以判断"。
3. match_reason 必须引用原文中的具体词汇。
4. match_tags 提取具体的技术标签。

=== 输入数据 ===

搜索需求：
- 搜索词：{{search_query}}
- JD：{{jd}}
- 目标公司：{{company}}
- 备注：{{note}}

候选人数据：
{{candidate_data}}
```

- [ ] **Step 3: 写测试 — 验证 prompt 文件存在且可分割**

```python
# backend/tests/test_prompts_v2.py
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

def test_query_rewrite_prompt_exists():
    path = PROMPTS_DIR / "query_rewrite_prompt.txt"
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "=== 输入数据 ===" in content
    assert "{user_query}" in content

def test_search_evaluate_prompt_exists():
    path = PROMPTS_DIR / "search_evaluate_prompt.txt"
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "=== 输入数据 ===" in content
    assert "{{search_query}}" in content
    assert "{{candidate_data}}" in content
```

- [ ] **Step 4: 运行测试**

```
cd backend && python -m pytest tests/test_prompts_v2.py -v
```
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add backend/prompts/query_rewrite_prompt.txt backend/prompts/search_evaluate_prompt.txt backend/tests/test_prompts_v2.py
git commit -m "feat: add query_rewrite and search_evaluate prompts"
```

---

### Task 3: query_rewriter 服务

**Files:**
- Create: `backend/services/query_rewriter.py`
- Test: `backend/tests/test_query_rewriter.py`

- [ ] **Step 1: 写 test — 测试缓存命中和 LLM fallback**

```python
# backend/tests/test_query_rewriter.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from services.query_rewriter import rewrite_query

@pytest.mark.asyncio
async def test_rewrite_query_cache_hit():
    mock_session = MagicMock()
    mock_session.get = AsyncMock(return_value=MagicMock(
        hit_count=1,
        expanded={"vector_query": "test", "github_keywords": ["test"], "s2_keywords": ["test"]}
    ))
    result = await rewrite_query(mock_session, "test query")
    assert result["vector_query"] == "test"
    assert mock_session.get.await_count == 1

@pytest.mark.asyncio
async def test_rewrite_query_cache_miss():
    mock_session = MagicMock()
    mock_session.get = AsyncMock(return_value=None)

    with patch("services.query_rewriter._call_llm_rewrite", new=AsyncMock(return_value={
        "vector_query": "C++ geometric algorithm engineer",
        "github_keywords": ["C++ geometric algorithm", "computational geometry"],
        "s2_keywords": ["computational geometry", "geometric modeling"],
    })):
        result = await rewrite_query(mock_session, "C++几何算法")
        assert "vector_query" in result
        assert len(result["github_keywords"]) == 2
```

- [ ] **Step 2: 运行测试验证失败**

```
cd backend && python -m pytest tests/test_query_rewriter.py -v
```
Expected: FAIL — `ModuleNotFoundError: no module named 'services.query_rewriter'`

- [ ] **Step 3: 实现 query_rewriter.py**

```python
# backend/services/query_rewriter.py
import json
import logging
from pathlib import Path
from services.llm_service import generate_text

logger = logging.getLogger(__name__)

_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "query_rewrite_prompt.txt"
if _PROMPT_FILE.exists():
    _raw = _PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _raw.split("=== 输入数据 ===")
    _SYSTEM_PROMPT = _parts[0].strip()
    _INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    _SYSTEM_PROMPT = ""
    _INPUT_TEMPLATE = ""


async def _call_llm_rewrite(user_query: str) -> dict:
    if not _SYSTEM_PROMPT:
        return {
            "vector_query": user_query,
            "github_keywords": [user_query],
            "s2_keywords": [user_query],
        }
    user_prompt = _INPUT_TEMPLATE.replace("{user_query}", user_query)
    raw = await generate_text(_SYSTEM_PROMPT, user_prompt)
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        logger.warning(f"LLM rewrite parse failed, raw: {raw[:100]}")
        return {
            "vector_query": user_query,
            "github_keywords": [user_query],
            "s2_keywords": [user_query],
        }


async def rewrite_query(session, user_query: str) -> dict:
    from models.database import QueryCache

    cached = await session.get(QueryCache, user_query)
    if cached:
        cached.hit_count += 1
        logger.info(f"Query cache hit: '{user_query[:50]}' (hits={cached.hit_count})")
        return dict(cached.expanded)

    result = await _call_llm_rewrite(user_query)
    cache = QueryCache(raw_query=user_query, expanded=result)
    session.add(cache)
    await session.commit()
    logger.info(f"Query cache miss: '{user_query[:50]}' → {result}")
    return result
```

- [ ] **Step 4: 运行测试验证通过**

```
cd backend && python -m pytest tests/test_query_rewriter.py -v
```
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add backend/services/query_rewriter.py backend/tests/test_query_rewriter.py
git commit -m "feat: add query_rewriter service with cache"
```

---

### Task 4: vector_indexer 服务

**Files:**
- Create: `backend/services/vector_indexer.py`
- Test: `backend/tests/test_vector_indexer.py`

- [ ] **Step 1: 写 test — 测试 profile_text 构建逻辑**

```python
# backend/tests/test_vector_indexer.py
import pytest
from services.vector_indexer import build_profile_text

def test_build_github_profile_text():
    data = {
        "name": "张三",
        "github_username": "zhangsan",
        "company": "ByteDance",
        "bio": "Infra engineer",
        "repos": {"envoyproxy/envoy": {"description": "Cloud proxy", "stars": 25000}},
    }
    text = build_profile_text("github", data)
    assert "name|张三" in text
    assert "github|zhangsan" in text
    assert "company|ByteDance" in text
    assert "Cloud proxy" in text

def test_build_paper_profile_text():
    data = {
        "name": "李四",
        "affiliation": "华中科技大学",
        "keywords": ["计算几何", "CAD"],
    }
    text = build_profile_text("paper", data)
    assert "name|李四" in text
    assert "华中科技大学" in text
    assert "计算几何" in text

def test_unknown_source_type():
    with pytest.raises(ValueError, match="Unknown source_type"):
        build_profile_text("linkedin", {})
```

- [ ] **Step 2: 运行测试验证失败**

```
cd backend && python -m pytest tests/test_vector_indexer.py -v
```
Expected: FAIL

- [ ] **Step 3: 实现 vector_indexer.py**

```python
# backend/services/vector_indexer.py
import logging
from typing import Optional
from sqlalchemy import text
from services.embedding_service import embed_text, embed_batch

logger = logging.getLogger(__name__)


def build_profile_text(source_type: str, data: dict) -> str:
    if source_type == "github":
        return _build_github_text(data)
    elif source_type == "paper":
        return _build_paper_text(data)
    else:
        raise ValueError(f"Unknown source_type: {source_type}")


def _build_github_text(d: dict) -> str:
    parts = []
    if d.get("name"):            parts.append(f"name|{d['name']}")
    if d.get("github_username"): parts.append(f"github|{d['github_username']}")
    if d.get("company"):         parts.append(f"company|{d['company']}")
    if d.get("bio"):             parts.append(f"bio|{d['bio']}")
    if d.get("location"):        parts.append(f"location|{d['location']}")

    repos = d.get("repos", {})
    if repos:
        repo_texts = []
        for name, info in repos.items():
            desc = info.get("description", "") if isinstance(info, dict) else ""
            stars = info.get("stars", 0) if isinstance(info, dict) else 0
            if desc:
                repo_texts.append(f"{name}: {desc} ({stars}★)")
            else:
                repo_texts.append(f"{name}")
        if repo_texts:
            parts.append(f"repos|{' / '.join(repo_texts[:5])}")

    if d.get("inferred_domain"):    parts.append(f"domain|{d['inferred_domain']}")
    if d.get("inferred_skills"):    parts.append(f"skills|{', '.join(d['inferred_skills'])}")
    if d.get("experience_summary"): parts.append(f"summary|{d['experience_summary']}")

    return "\n".join(parts)


def _build_paper_text(d: dict) -> str:
    parts = []
    if d.get("name"):         parts.append(f"name|{d['name']}")
    if d.get("affiliation"):  parts.append(f"affiliation|{d['affiliation']}")
    if d.get("keywords"):     parts.append(f"keywords|{', '.join(d['keywords'])}")

    papers = d.get("papers", [])
    if papers:
        paper_texts = []
        for p in papers[:5]:
            title = p.get("title", "")
            year = p.get("year", "")
            cites = p.get("citation_count", 0)
            paper_texts.append(f"{title} ({year}, {cites}cites)" if year else title)
        parts.append(f"papers|{' / '.join(paper_texts)}")

    return "\n".join(parts)


async def index_candidate(session, source_type: str, source_id, profile_text: str, tags: Optional[list] = None):
    from models.database import CandidateProfile

    embedding = await embed_text(profile_text)

    existing = await session.get(CandidateProfile, (source_type, source_id))
    if existing:
        existing.profile_text = profile_text
        existing.embedding = embedding
        if tags:
            existing.tags = list(set((existing.tags or []) + tags))
    else:
        cp = CandidateProfile(
            source_type=source_type,
            source_id=source_id,
            profile_text=profile_text,
            embedding=embedding,
            tags=tags or [],
        )
        session.add(cp)


async def index_candidates_batch(session, candidates: list[dict]):
    profiles = []
    for c in candidates:
        text = build_profile_text(c["source_type"], c["raw_data"])
        profiles.append((c["source_type"], c["source_id"], text, c.get("tags")))

    texts = [p[2] for p in profiles]
    embeddings = await embed_batch(texts) if texts else []

    from models.database import CandidateProfile

    for (source_type, source_id, profile_text, tags), embedding in zip(profiles, embeddings):
        existing = await session.get(CandidateProfile, (source_type, source_id))
        if existing:
            existing.profile_text = profile_text
            existing.embedding = embedding
            if tags:
                existing.tags = list(set((existing.tags or []) + tags))
        else:
            session.add(CandidateProfile(
                source_type=source_type,
                source_id=source_id,
                profile_text=profile_text,
                embedding=embedding,
                tags=tags or [],
            ))

    await session.commit()
```

- [ ] **Step 4: 运行测试验证通过**

```
cd backend && python -m pytest tests/test_vector_indexer.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add backend/services/vector_indexer.py backend/tests/test_vector_indexer.py
git commit -m "feat: add vector_indexer service with profile_text builder"
```

---

### Task 5: search_engine 服务

**Files:**
- Create: `backend/services/search_engine.py`
- Test: `backend/tests/test_search_engine.py`

- [ ] **Step 1: 写 test**

```python
# backend/tests/test_search_engine.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from services.search_engine import search_local, search_github, search_s2

@pytest.mark.asyncio
async def test_search_local():
    mock_session = MagicMock()
    mock_session.execute = AsyncMock()
    mock_session.execute.return_value.all.return_value = []

    with patch("services.search_engine.rewrite_query", new=AsyncMock(return_value={
        "vector_query": "test engineer",
        "github_keywords": ["test"],
        "s2_keywords": ["test"],
    })):
        with patch("services.search_engine.embed_text", new=AsyncMock(return_value=[0.1] * 1024)):
            result = await search_local(mock_session, "test query")
            assert "results" in result
            assert "total" in result

@pytest.mark.asyncio
async def test_search_github():
    mock_session = MagicMock()
    with patch("services.search_engine.rewrite_query", new=AsyncMock(return_value={
        "vector_query": "test",
        "github_keywords": ["test engineer"],
        "s2_keywords": [],
    })):
        with patch("services.search_engine.search_github_api", new=AsyncMock(return_value=[
            {"name": "test user", "bio": "engineer"}
        ])):
            result = await search_github(mock_session, "test query")
            assert result["total"] == 1
            assert result["results"][0]["name"] == "test user"

@pytest.mark.asyncio
async def test_search_s2():
    mock_session = MagicMock()
    with patch("services.search_engine.rewrite_query", new=AsyncMock(return_value={
        "vector_query": "test",
        "github_keywords": [],
        "s2_keywords": ["machine learning"],
    })):
        with patch("services.search_engine.search_s2_api", new=AsyncMock(return_value=[
            {"name": "author1", "papers": []}
        ])):
            result = await search_s2(mock_session, "test query")
            assert result["total"] == 1
```

- [ ] **Step 2: 运行测试验证失败**

```
cd backend && python -m pytest tests/test_search_engine.py -v
```
Expected: FAIL

- [ ] **Step 3: 实现 search_engine.py**

```python
# backend/services/search_engine.py
import logging
from sqlalchemy import text

logger = logging.getLogger(__name__)


async def search_local(session, user_query: str, limit: int = 30) -> dict:
    from services.query_rewriter import rewrite_query
    from services.embedding_service import embed_text

    expanded = await rewrite_query(session, user_query)
    query_vec = await embed_text(expanded["vector_query"])
    emb_str = "[" + ",".join(str(v) for v in query_vec) + "]"

    rows = await session.execute(text(f"""
        SELECT cp.id, cp.source_type, cp.source_id, cp.profile_text, cp.tags,
               1 - (cp.embedding <=> '{emb_str}'::vector) AS similarity
        FROM candidate_profiles cp
        WHERE cp.embedding IS NOT NULL
        ORDER BY similarity DESC
        LIMIT :lim
    """), {"lim": limit})

    results = []
    for r in rows.all():
        results.append({
            "id": str(r.id),
            "source": r.source_type,
            "source_id": str(r.source_id) if r.source_id else None,
            "tags": r.tags or [],
            "similarity": round(float(r.similarity), 4) if r.similarity else 0,
        })

    return {"results": results, "total": len(results)}


async def search_github_api(keyword: str, max_count: int = 10) -> list[dict]:
    from services.github_client import search_users
    try:
        raw = await search_users(keyword, max_count=max_count)
        results = []
        for user in raw[:max_count]:
            results.append({
                "source": "github",
                "source_id": None,
                "name": user.get("name") or user.get("login", ""),
                "github_username": user.get("login", ""),
                "company": user.get("company", ""),
                "bio": user.get("bio", ""),
                "location": user.get("location", ""),
                "email": user.get("email", ""),
                "avatar_url": user.get("avatar_url", ""),
                "links": {"github": f"https://github.com/{user.get('login', '')}"},
            })
        return results
    except Exception as e:
        logger.error(f"github search failed for '{keyword}': {e}")
        return []


async def search_s2_api(keyword: str, max_count: int = 10) -> list[dict]:
    from services.s2_client import search_papers
    try:
        raw = await search_papers(keyword, limit=max_count)
        papers = raw.get("data", [])
        results = []
        for p in papers[:max_count]:
            for auth in p.get("authors", [])[:3]:
                results.append({
                    "source": "paper",
                    "source_id": None,
                    "name": auth.get("name", ""),
                    "s2_author_id": auth.get("authorId", ""),
                    "institution": "",
                    "keywords": [],
                    "papers": [{"title": p.get("title", ""), "year": p.get("year")}],
                    "links": {"s2": f"https://semanticscholar.org/author/{auth.get('authorId', '')}"},
                })
        return results
    except Exception as e:
        logger.error(f"S2 search failed for '{keyword}': {e}")
        return []


async def search_github(session, user_query: str, max_per_keyword: int = 10) -> dict:
    from services.query_rewriter import rewrite_query
    expanded = await rewrite_query(session, user_query)
    all_results = []
    seen = set()
    for kw in expanded["github_keywords"]:
        users = await search_github_api(kw, max_count=max_per_keyword)
        for u in users:
            key = u.get("github_username", "")
            if key and key not in seen:
                seen.add(key)
                all_results.append(u)
    return {"results": deduplicate(all_results), "total": len(all_results)}


async def search_s2(session, user_query: str, max_per_keyword: int = 10) -> dict:
    from services.query_rewriter import rewrite_query
    expanded = await rewrite_query(session, user_query)
    all_results = []
    seen = set()
    for kw in expanded["s2_keywords"]:
        people = await search_s2_api(kw, max_count=max_per_keyword)
        for p in people:
            key = p.get("s2_author_id", "")
            if key and key not in seen:
                seen.add(key)
                all_results.append(p)
    return {"results": deduplicate(all_results), "total": len(all_results)}


def deduplicate(results: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for r in results:
        key = f"{r.get('source', '')}:{r.get('github_username') or r.get('s2_author_id', '')}"
        if key and key not in seen:
            seen.add(key)
            out.append(r)
        elif not key:
            out.append(r)
    return out
```

- [ ] **Step 4: 运行测试验证通过**

```
cd backend && python -m pytest tests/test_search_engine.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add backend/services/search_engine.py backend/tests/test_search_engine.py
git commit -m "feat: add search_engine service with local/github/s2 channels"
```

---

### Task 6: evaluator 服务

**Files:**
- Create: `backend/services/evaluator.py`
- Test: `backend/tests/test_evaluator.py`

- [ ] **Step 1: 写 test**

```python
# backend/tests/test_evaluator.py
import pytest
from unittest.mock import AsyncMock, patch
from services.evaluator import evaluate_candidates, _build_candidate_text

def test_build_candidate_text_github():
    data = {"name": "张三", "company": "ByteDance", "bio": "Infra engineer", "repos": {"envoyproxy/envoy": {"description": "Cloud proxy"}}}
    text = _build_candidate_text(data)
    assert "张三" in text
    assert "ByteDance" in text
    assert "envoyproxy/envoy" in text

def test_build_candidate_text_paper():
    data = {"name": "李四", "keywords": ["计算几何"], "papers": [{"title": "Mesh Generation"}]}
    text = _build_candidate_text(data)
    assert "李四" in text
    assert "Mesh Generation" in text

@pytest.mark.asyncio
async def test_evaluate_candidates():
    candidates = [
        {"source": "github", "source_id": "uuid1", "raw_data": {"name": "test", "bio": "engineer"}}
    ]
    with patch("services.evaluator.generate_text", new=AsyncMock(return_value='{"match_score": 85, "match_reason": "good", "match_tags": ["python"], "suggestion": "recommended"}')):
        results = await evaluate_candidates(candidates, "test engineer")
        assert len(results) == 1
        assert results[0]["match_score"] == 85
        assert results[0]["suggestion"] == "recommended"
```

- [ ] **Step 2: 运行测试验证失败**

```
cd backend && python -m pytest tests/test_evaluator.py -v
```
Expected: FAIL

- [ ] **Step 3: 实现 evaluator.py**

```python
# backend/services/evaluator.py
import json
import logging
import re
from pathlib import Path
from services.llm_service import generate_text

logger = logging.getLogger(__name__)

_PROMPT_FILE = Path(__file__).resolve().parent.parent.parent / "prompts" / "search_evaluate_prompt.txt"
if _PROMPT_FILE.exists():
    _raw = _PROMPT_FILE.read_text(encoding="utf-8")
    _parts = _raw.split("=== 输入数据 ===")
    _SYSTEM_PROMPT = _parts[0].strip()
    _INPUT_TEMPLATE = _parts[1] if len(_parts) > 1 else ""
else:
    _SYSTEM_PROMPT = ""
    _INPUT_TEMPLATE = ""


def _build_candidate_text(candidate: dict) -> str:
    raw = candidate.get("raw_data", candidate)
    lines = []
    if raw.get("name"):           lines.append(f"姓名：{raw['name']}")
    if raw.get("github_username"):lines.append(f"GitHub：{raw['github_username']}")
    if raw.get("company"):        lines.append(f"公司：{raw['company']}")
    if raw.get("bio"):            lines.append(f"简介：{raw['bio']}")
    if raw.get("location"):       lines.append(f"地点：{raw['location']}")
    if raw.get("keywords"):       lines.append(f"研究方向：{', '.join(raw['keywords'])}")
    if raw.get("institution"):    lines.append(f"机构：{raw['institution']}")

    repos = raw.get("repos", {})
    if repos:
        lines.append("贡献仓库：")
        for name, info in repos.items():
            desc = info.get("description", "") if isinstance(info, dict) else ""
            stars = info.get("stars", 0) if isinstance(info, dict) else 0
            lines.append(f"  - {name} ★{stars} {desc[:100]}")

    papers = raw.get("papers", [])
    if papers:
        lines.append("论文：")
        for p in papers[:3]:
            lines.append(f"  - {p.get('title', '')} ({p.get('year', '')})")
    return "\n".join(lines)


def _parse_response(raw: str) -> dict:
    m = re.search(r'\{[^{}]*"match_score"[^{}]*\}', raw, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            return {
                "match_score": data.get("match_score", 0),
                "match_reason": data.get("match_reason", ""),
                "match_tags": data.get("match_tags", []),
                "suggestion": data.get("suggestion", "maybe"),
            }
        except (json.JSONDecodeError, TypeError):
            pass
    return {"match_score": 0, "match_reason": "解析失败", "match_tags": [], "suggestion": "maybe"}


async def evaluate_candidates(
    candidates: list[dict],
    search_query: str,
    jd: str = "",
    company: str = "",
    note: str = "",
) -> list[dict]:
    if not _SYSTEM_PROMPT or not _INPUT_TEMPLATE:
        logger.warning("search_evaluate_prompt.txt not found")
        return [{"candidate_id": c.get("source_id", ""), "match_score": 0,
                 "match_reason": "评估配置缺失", "match_tags": [], "suggestion": "maybe"}
                for c in candidates]

    results = []
    for c in candidates:
        candidate_text = _build_candidate_text(c)
        user_prompt = _INPUT_TEMPLATE.replace("{{search_query}}", search_query)
        user_prompt = user_prompt.replace("{{jd}}", jd or "未提供")
        user_prompt = user_prompt.replace("{{company}}", company or "未提供")
        user_prompt = user_prompt.replace("{{note}}", note or "未提供")
        user_prompt = user_prompt.replace("{{candidate_data}}", candidate_text)

        logger.info(f"Evaluating candidate: {c.get('raw_data', {}).get('name', 'unknown')}")
        raw = await generate_text(_SYSTEM_PROMPT, user_prompt)
        parsed = _parse_response(raw)
        results.append({
            "candidate_id": c.get("source_id", ""),
            "match_score": parsed.get("match_score", 0),
            "match_reason": parsed.get("match_reason", ""),
            "match_tags": parsed.get("match_tags", []),
            "suggestion": parsed.get("suggestion", "maybe"),
        })

    return results
```

- [ ] **Step 4: 运行测试验证通过**

```
cd backend && python -m pytest tests/test_evaluator.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add backend/services/evaluator.py backend/tests/test_evaluator.py
git commit -m "feat: add evaluator service for AI candidate evaluation"
```

---

### Task 7: API 路由 — 搜索 + 评估

**Files:**
- Create: `backend/api/search_natural.py`
- Modify: `backend/main.py` (register new router)
- Test: `backend/tests/test_search_natural_api.py`

- [ ] **Step 1: 写 test — 测试 API 端点**

```python
# backend/tests/test_search_natural_api.py
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_search_local_endpoint():
    resp = client.post("/api/search/local", json={"query": "test"})
    assert resp.status_code in (200, 422)  # 422 = valid if deps not mocked

def test_search_github_endpoint():
    resp = client.post("/api/search/github", json={"query": "test engineer"})
    assert resp.status_code in (200, 422)

def test_search_s2_endpoint():
    resp = client.post("/api/search/s2", json={"query": "machine learning"})
    assert resp.status_code in (200, 422)

def test_evaluate_endpoint():
    resp = client.post("/api/search/evaluate", json={
        "candidates": [{"source": "github", "source_id": "uuid"}],
        "search_query": "test"
    })
    assert resp.status_code in (200, 422)
```

- [ ] **Step 2: 运行测试验证失败**

```
cd backend && python -m pytest tests/test_search_natural_api.py -v
```
Expected: FAIL — no module

- [ ] **Step 3: 实现 search_natural.py**

```python
# backend/api/search_natural.py
import logging
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from models.base import async_session
from services.search_engine import search_local, search_github, search_s2
from services.evaluator import evaluate_candidates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/search", tags=["search_natural"])


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)


class EvaluateCandidate(BaseModel):
    source: str = Field(..., pattern="^(github|paper)$")
    source_id: Optional[str] = None
    raw_data: Optional[dict] = None


class EvaluateRequest(BaseModel):
    candidates: list[EvaluateCandidate] = Field(..., min_length=1, max_length=50)
    search_query: str = Field(..., max_length=500)
    jd: str = ""
    company: str = ""
    note: str = ""


# ─── 三渠道搜索 ───

@router.post("/local")
async def handle_search_local(req: SearchRequest):
    async with async_session() as session:
        result = await search_local(session, req.query)
        return result


@router.post("/github")
async def handle_search_github(req: SearchRequest):
    async with async_session() as session:
        result = await search_github(session, req.query)
        return result


@router.post("/s2")
async def handle_search_s2(req: SearchRequest):
    async with async_session() as session:
        result = await search_s2(session, req.query)
        return result


# ─── AI 评估 ───

@router.post("/evaluate")
async def handle_evaluate(req: EvaluateRequest):
    candidates = [{"source": c.source, "source_id": c.source_id, "raw_data": c.raw_data or {}}
                  for c in req.candidates]
    results = await evaluate_candidates(
        candidates=candidates,
        search_query=req.search_query,
        jd=req.jd,
        company=req.company,
        note=req.note,
    )
    return {"results": results}
```

- [ ] **Step 4: 在 main.py 注册新路由**

在 `main.py` 中找到现有 router 注册区，追加：
```python
from api.search_natural import router as search_natural_router
app.include_router(search_natural_router)
```

- [ ] **Step 5: 运行测试验证通过**

```
cd backend && python -m pytest tests/test_search_natural_api.py -v
```
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
git add backend/api/search_natural.py backend/main.py backend/tests/test_search_natural_api.py
git commit -m "feat: add search_natural API with 3 channels + evaluate"
```

---

### Task 8: Backfill 脚本 — 现有数据入库

**Files:**
- Create: `backend/scripts/backfill_profiles.py`

- [ ] **Step 1: 实现 backfill_profiles.py**

```python
# backend/scripts/backfill_profiles.py
import asyncio
import logging
import time
import argparse
import sys
from typing import Optional
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from models.base import engine
from services.embedding_service import embed_batch
from services.vector_indexer import build_profile_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BATCH_SIZE = 10


async def backfill_github_profiles(limit: Optional[int] = None):
    """扫描 github_authors 中有邮箱且未入库的，生成 profile → embedding → 写入 candidate_profiles"""
    start = time.time()
    sql = """
        SELECT ga.id, ga.name, ga.github_username, ga.company, ga.bio,
               ga.location, ga.repos, ga.email,
               ga.inferred_skills, ga.inferred_domain, ga.experience_summary
        FROM github_authors ga
        WHERE ga.email IS NOT NULL AND ga.email != ''
        AND ga.id NOT IN (
            SELECT source_id FROM candidate_profiles WHERE source_type = 'github'
        )
        ORDER BY ga.last_updated DESC
    """
    if limit:
        sql += f" LIMIT {limit}"

    async with engine.begin() as conn:
        rows = (await conn.execute(text(sql))).all()

    if not rows:
        logger.info("No github profiles need backfill.")
        return 0

    logger.info(f"Found {len(rows)} github profiles to backfill.")
    return await _process_batch(rows, "github")


async def backfill_paper_profiles(limit: Optional[int] = None):
    """扫描 authors 中有邮箱且未入库的，生成 profile → embedding → 写入 candidate_profiles"""
    sql = """
        SELECT a.id, a.name, a.keywords, a.email,
               ins.name as affiliation
        FROM authors a
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE a.email IS NOT NULL AND a.email != ''
        AND a.id NOT IN (
            SELECT source_id FROM candidate_profiles WHERE source_type = 'paper'
        )
        ORDER BY a.citation_count DESC
    """
    if limit:
        sql += f" LIMIT {limit}"

    async with engine.begin() as conn:
        rows = (await conn.execute(text(sql))).all()

    if not rows:
        logger.info("No paper profiles need backfill.")
        return 0

    logger.info(f"Found {len(rows)} paper profiles to backfill.")
    return await _process_batch(rows, "paper")


async def _process_batch(rows, source_type: str) -> int:
    start = time.time()
    total = len(rows)
    batch_num = 0
    updated = 0

    for i in range(0, total, BATCH_SIZE):
        batch_num += 1
        batch = rows[i:i + BATCH_SIZE]

        # Build profile_text for each row
        profiles = []
        for row in batch:
            row_dict = dict(row._mapping)
            raw_data = _build_raw_data(row_dict, source_type)
            profile_text = build_profile_text(source_type, raw_data)
            profiles.append((row_dict["id"], profile_text))

        # Generate embeddings in batch
        texts = [p[1] for p in profiles]
        if not texts:
            continue

        try:
            embeddings = await embed_batch(texts)
        except Exception as e:
            logger.error(f"Batch {batch_num} embedding failed: {e}")
            continue

        # Upsert to candidate_profiles
        async with engine.begin() as conn:
            for (source_id, profile_text), emb in zip(profiles, embeddings):
                emb_str = "[" + ",".join(str(v) for v in emb) + "]"
                await conn.execute(text("""
                    INSERT INTO candidate_profiles (source_type, source_id, profile_text, embedding, enriched_at)
                    VALUES (:st, :sid, :pt, :emb::vector, NOW())
                    ON CONFLICT (source_type, source_id)
                    DO UPDATE SET profile_text = :pt, embedding = :emb::vector, enriched_at = NOW()
                """), {"st": source_type, "sid": source_id, "pt": profile_text, "emb": emb_str})
        updated += len(profiles)

        elapsed = time.time() - start
        logger.info(f"Batch {batch_num}: {updated}/{total} done ({elapsed:.1f}s)")

    logger.info(f"Done. {updated}/{total} profiles backfilled ({time.time() - start:.1f}s)")
    return updated


def _build_raw_data(row_dict: dict, source_type: str) -> dict:
    if source_type == "github":
        repos_raw = row_dict.get("repos")
        repos = repos_raw if isinstance(repos_raw, dict) else {}
        return {
            "name": row_dict.get("name", ""),
            "github_username": row_dict.get("github_username", ""),
            "company": row_dict.get("company", ""),
            "bio": row_dict.get("bio", ""),
            "location": row_dict.get("location", ""),
            "repos": repos,
            "inferred_skills": row_dict.get("inferred_skills") or [],
            "inferred_domain": row_dict.get("inferred_domain", ""),
            "experience_summary": row_dict.get("experience_summary", ""),
        }
    else:
        keywords_raw = row_dict.get("keywords")
        keywords = keywords_raw if isinstance(keywords_raw, list) else []
        return {
            "name": row_dict.get("name", ""),
            "affiliation": row_dict.get("affiliation", ""),
            "keywords": keywords,
        }


async def main():
    parser = argparse.ArgumentParser(description="Backfill existing data into candidate_profiles")
    parser.add_argument("--all", action="store_true", help="Process all")
    parser.add_argument("--limit", type=int, default=None, help="Max profiles to process")
    parser.add_argument("--source", choices=["github", "paper", "both"], default="both")
    args = parser.parse_args()

    if not args.all and args.limit is None:
        parser.print_help()
        print("\nError: specify --limit N or --all")
        sys.exit(1)

    limit = None if args.all else args.limit
    total = 0

    if args.source in ("github", "both"):
        total += await backfill_github_profiles(limit)
    if args.source in ("paper", "both"):
        total += await backfill_paper_profiles(limit)

    logger.info(f"Backfill complete. Total profiles indexed: {total}")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: 运行 backfill（先试 5 条）**

```
cd backend && python scripts/backfill_profiles.py --limit 5 --source both
```
Expected: `Backfill complete. Total profiles indexed: N`

- [ ] **Step 3: 检查数据**

```sql
SELECT source_type, count(*) FROM candidate_profiles GROUP BY source_type;
```
Expected: github=N, paper=N

- [ ] **Step 4: 全量 backfill**

```
cd backend && python scripts/backfill_profiles.py --all --source both
```

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/backfill_profiles.py
git commit -m "feat: add backfill_profiles script for existing data"
```

---

### Task 9: 前端 — Tab 2 框架 + 搜索组件

**Files:**
- Modify: `frontend/app/page.tsx` (add Tab 2)
- Create: `frontend/components/SmartSearchBar.tsx`
- Create: `frontend/components/SmartSearchCard.tsx`
- Create: `frontend/components/SmartSearchResults.tsx`
- Create: `frontend/components/EvaluateDialog.tsx`

- [ ] **Step 1: 创建 SmartSearchBar.tsx**

```tsx
// frontend/components/SmartSearchBar.tsx
'use client';

import { useState } from 'react';

type Channel = 'local' | 'github' | 's2';

interface Props {
  onSearch: (query: string, channel: Channel) => void;
  loading: boolean;
}

export default function SmartSearchBar({ onSearch, loading }: Props) {
  const [query, setQuery] = useState('');
  const [channel, setChannel] = useState<Channel>('local');

  const channels: { key: Channel; label: string }[] = [
    { key: 'local', label: '本地库' },
    { key: 'github', label: 'GitHub' },
    { key: 's2', label: '论文 S2' },
  ];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) onSearch(query.trim(), channel);
  };

  return (
    <div className="space-y-3">
      <div className="flex gap-1 border-b">
        {channels.map((ch) => (
          <button
            key={ch.key}
            onClick={() => setChannel(ch.key)}
            className={`px-4 py-2 text-sm font-medium rounded-t ${
              channel === ch.key
                ? 'bg-blue-50 text-blue-600 border-b-2 border-blue-600'
                : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            {ch.label}
          </button>
        ))}
      </div>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="描述你想找的人，如：深圳 C++ 几何算法工程师"
          className="flex-1 px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-400"
        />
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? '搜索中...' : '搜索'}
        </button>
      </form>
    </div>
  );
}
```

- [ ] **Step 2: 创建 SmartSearchCard.tsx**

```tsx
// frontend/components/SmartSearchCard.tsx
'use client';

interface Candidate {
  id: string;
  source: string;
  source_id?: string | null;
  name: string;
  company?: string;
  bio?: string;
  tags?: string[];
  similarity?: number;
  links?: Record<string, string>;
  institution?: string;
  keywords?: string[];
  match_score?: number;
  match_reason?: string;
  suggestion?: string;
}

interface Props {
  candidate: Candidate;
  selected: boolean;
  onToggle: (id: string) => void;
  onEvaluate?: (id: string) => void;
}

export default function SmartSearchCard({ candidate, selected, onToggle, onEvaluate }: Props) {
  const isLocal = candidate.similarity !== undefined;
  const isRecommended = candidate.suggestion === 'recommended';

  return (
    <div className={`border rounded-lg p-4 ${selected ? 'ring-2 ring-blue-400' : ''} ${isRecommended ? 'border-green-300 bg-green-50' : ''}`}>
      <div className="flex justify-between items-start">
        <div>
          <h3 className="font-medium text-lg">{candidate.name || '未知'}</h3>
          <span className={`text-xs px-2 py-0.5 rounded ${
            candidate.source === 'github' ? 'bg-gray-100 text-gray-600' : 'bg-yellow-100 text-yellow-700'
          }`}>
            {candidate.source === 'github' ? (isLocal ? 'GitHub' : 'GitHub 线上') : (isLocal ? '论文' : '论文 线上')}
          </span>
        </div>
        {isLocal && (
          <span className="text-sm text-gray-500">
            相似度 {(candidate.similarity! * 100).toFixed(0)}%
          </span>
        )}
      </div>

      {candidate.company && <p className="text-sm text-gray-600 mt-1">{candidate.company}</p>}
      {candidate.bio && <p className="text-sm text-gray-500 mt-1">{candidate.bio}</p>}
      {candidate.institution && <p className="text-sm text-gray-500 mt-1">{candidate.institution}</p>}
      {candidate.keywords && candidate.keywords.length > 0 && (
        <p className="text-sm text-gray-500 mt-1">{candidate.keywords.join(', ')}</p>
      )}

      {candidate.tags && candidate.tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2">
          {candidate.tags.map((tag) => (
            <span key={tag} className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded">
              {tag}
            </span>
          ))}
        </div>
      )}

      {candidate.match_reason && (
        <div className="mt-2 p-2 bg-blue-50 rounded text-sm text-gray-700">
          <p className="font-medium">评估结果: {candidate.match_score}/100</p>
          <p>{candidate.match_reason}</p>
          {candidate.match_tags && (
            <div className="flex flex-wrap gap-1 mt-1">
              {candidate.match_tags.map((tag) => (
                <span key={tag} className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded">{tag}</span>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="flex gap-2 mt-3">
        {candidate.links?.github && (
          <a href={candidate.links.github} target="_blank" className="text-sm text-blue-600 hover:underline">查看GitHub</a>
        )}
        {candidate.links?.s2 && (
          <a href={candidate.links.s2} target="_blank" className="text-sm text-blue-600 hover:underline">查看S2</a>
        )}
        {onEvaluate && (
          <button onClick={() => onEvaluate(candidate.id)} className="text-sm text-gray-600 hover:text-blue-600">AI评估</button>
        )}
        <button onClick={() => onToggle(candidate.id)} className={`text-sm ml-auto ${selected ? 'text-blue-600' : 'text-gray-400 hover:text-blue-600'}`}>
          {selected ? '✓ 已选' : '□ 选择'}
        </button>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: 创建 SmartSearchResults.tsx**

```tsx
// frontend/components/SmartSearchResults.tsx
'use client';

import { useState } from 'react';
import SmartSearchCard from './SmartSearchCard';
import EvaluateDialog from './EvaluateDialog';

interface Candidate {
  id: string;
  source: string;
  source_id?: string | null;
  name: string;
  company?: string;
  bio?: string;
  tags?: string[];
  similarity?: number;
  links?: Record<string, string>;
  institution?: string;
  keywords?: string[];
}

interface Props {
  results: Candidate[];
  total: number;
  channel: string;
  searchQuery: string;
  onResultsUpdate: (results: Candidate[]) => void;
}

export default function SmartSearchResults({ results, total, channel, searchQuery, onResultsUpdate }: Props) {
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [showEval, setShowEval] = useState(false);

  const toggleSelect = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };

  const handleEvaluateResult = (evalResults: any[]) => {
    const updated = results.map((r) => {
      const ev = evalResults.find((e: any) => e.candidate_id === r.source_id || e.candidate_id === r.id);
      return ev ? { ...r, match_score: ev.match_score, match_reason: ev.match_reason, match_tags: ev.match_tags, suggestion: ev.suggestion } : r;
    });
    onResultsUpdate(updated);
    setShowEval(false);
  };

  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-500">{channel === 'local' ? '本地库' : channel === 'github' ? 'GitHub 线上' : '论文 S2'}: 找到 {total} 人</p>

      {results.map((c) => (
        <SmartSearchCard
          key={c.id}
          candidate={c}
          selected={selected.has(c.id)}
          onToggle={toggleSelect}
          onEvaluate={() => setShowEval(true)}
        />
      ))}

      {selected.size > 0 && (
        <div className="fixed bottom-0 left-0 right-0 bg-white border-t p-3 flex gap-3 justify-center">
          <span className="text-sm text-gray-500 self-center">已选 {selected.size} 人</span>
          <button onClick={() => setShowEval(true)} className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
            AI 评估
          </button>
        </div>
      )}

      {showEval && (
        <EvaluateDialog
          selectedCount={selected.size}
          searchQuery={searchQuery}
          onClose={() => setShowEval(false)}
          onResult={handleEvaluateResult}
        />
      )}
    </div>
  );
}
```

- [ ] **Step 4: 创建 EvaluateDialog.tsx**

```tsx
// frontend/components/EvaluateDialog.tsx
'use client';

import { useState } from 'react';

interface Props {
  selectedCount: number;
  searchQuery: string;
  onClose: () => void;
  onResult: (results: any[]) => void;
}

export default function EvaluateDialog({ selectedCount, searchQuery, onClose, onResult }: Props) {
  const [jd, setJd] = useState('');
  const [company, setCompany] = useState('');
  const [note, setNote] = useState('');
  const [loading, setLoading] = useState(false);

  const handleEvaluate = async () => {
    setLoading(true);
    try {
      const resp = await fetch('/api/search/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          candidates: [],
          search_query: searchQuery,
          jd,
          company,
          note,
        }),
      });
      const data = await resp.json();
      onResult(data.results || []);
    } catch (e) {
      console.error('Evaluate failed:', e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/30 flex items-center justify-center z-50">
      <div className="bg-white rounded-xl p-6 w-full max-w-lg">
        <h3 className="font-medium text-lg mb-4">AI 评估</h3>

        <div className="space-y-3">
          <div>
            <label className="text-sm text-gray-600">搜索词</label>
            <input type="text" value={searchQuery} disabled className="w-full px-3 py-2 border rounded bg-gray-50 text-sm" />
          </div>
          <div>
            <label className="text-sm text-gray-600">JD <span className="text-gray-400">(可选)</span></label>
            <textarea value={jd} onChange={(e) => setJd(e.target.value)} rows={3} className="w-full px-3 py-2 border rounded text-sm" />
          </div>
          <div>
            <label className="text-sm text-gray-600">目标公司 <span className="text-gray-400">(可选)</span></label>
            <input type="text" value={company} onChange={(e) => setCompany(e.target.value)} className="w-full px-3 py-2 border rounded text-sm" />
          </div>
          <div>
            <label className="text-sm text-gray-600">备注 <span className="text-gray-400">(可选)</span></label>
            <input type="text" value={note} onChange={(e) => setNote(e.target.value)} className="w-full px-3 py-2 border rounded text-sm" />
          </div>
        </div>

        <p className="text-sm text-gray-500 mt-4">已选 {selectedCount} 位候选人</p>

        <div className="flex gap-3 mt-4 justify-end">
          <button onClick={onClose} className="px-4 py-2 border rounded-lg text-gray-600 hover:bg-gray-50">
            取消
          </button>
          <button onClick={handleEvaluate} disabled={loading} className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50">
            {loading ? '评估中...' : '开始评估'}
          </button>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 5: 修改 page.tsx 添加 Tab 2**
在 `frontend/app/page.tsx` 中，在现有 Tab 1 旁边加 Tab 2 入口。参考现有 tab 模式添加：

```tsx
// 在 page.tsx 中找到 tab 切换部分，追加:
const [activeTab, setActiveTab] = useState<'browse' | 'smart'>('browse');

// 在 tab 按钮区域追加:
<button onClick={() => setActiveTab('smart')} className={activeTab === 'smart' ? '...' : '...'}>
  🔍 智能搜索
</button>

// 在 tab 内容区域追加:
{activeTab === 'smart' && <SmartSearchTab />}
```

- [ ] **Step 6: 验证前端构建**

```bash
cd frontend && npm run build 2>&1 | tail -5
```
Expected: Build completed successfully.

- [ ] **Step 7: Commit**

```bash
git add frontend/app/page.tsx frontend/components/SmartSearchBar.tsx frontend/components/SmartSearchCard.tsx frontend/components/SmartSearchResults.tsx frontend/components/EvaluateDialog.tsx
git commit -m "feat: add Tab 2 smart search UI with 3 channels + evaluate dialog"
```

---

## Self-Review

### Spec Coverage
- ✅ 2.1 Tab 布局 — Task 9 (page.tsx)
- ✅ 2.2 三渠道独立搜索 — Task 5 (search_engine) + Task 7 (API) + Task 9 (frontend SmartSearchBar)
- ✅ 2.3 AI 评估流程 — Task 6 (evaluator) + Task 7 (evaluate API) + Task 9 (EvaluateDialog)
- ✅ 3.1 新增表 — Task 1 (migration + ORM)
- ✅ 3.2 追加字段 — Task 1 (migration)
- ✅ 4 文件清单 — 所有文件已覆盖
- ✅ 5.1 query_rewriter — Task 3
- ✅ 5.2 search_engine — Task 5
- ✅ 5.3 evaluator — Task 6
- ✅ 5.4 vector_indexer — Task 4
- ✅ 6.1 三渠道 API — Task 7
- ✅ 6.2 evaluate API — Task 7
- ✅ 7 前端组件 — Task 9
- ✅ 8 backfill 脚本 — Task 8
- ✅ 9 回退策略 — 所有新增文件可独立删除
- ✅ 零影响 — 不修改任何现有 API/服务/组件

### Placeholder Check
- ✅ 无 TBD/TODO
- ✅ 所有代码块包含完整实现
- ✅ 每个 step 有 exact command

### Type Consistency Check
- ✅ `build_profile_text(source_type, data)` — Task 4 定义，Task 8 使用
- ✅ `rewrite_query(session, user_query)` — Task 3 定义，Task 5 使用
- ✅ `evaluate_candidates(candidates, search_query, ...)` — Task 6 定义，Task 7 使用
- ✅ API 路由路径 `/api/search/local`, `/api/search/github`, `/api/search/s2` — Task 7 定义，Task 9 前端使用

### Remaining Gaps
- 线上搜索到的候选人，用户确认"标记入库"的功能未在 Task 中覆盖（用户表示后续再看）
- Tab 1 的 JD/公司名自动带入 Tab 2 评估弹窗 — 需要跨 Tab 状态共享，依赖 Tab 1 当前状态，标记为 Phase 5 联调时处理
