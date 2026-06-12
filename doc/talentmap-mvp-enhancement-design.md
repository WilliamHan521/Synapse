# TalentMap MVP 增强设计方案

> **版本**: v1.0
> **状态**: Draft
> **最后更新**: 2026-06-01
> **设计目标**: 对标 Juicebox MVP 核心体验，不破坏现有功能

---

## 1. 设计原则

1. **零影响** — 所有新功能只新增文件，不改动已有代码
2. **Tab 隔离** — 新功能在一个独立 Tab 中运行，与现有功能完全隔离
3. **渐进构建** — 先做核心搜索闭环，再补 enrich 和评估

---

## 2. 整体架构

### 2.1 Tab 布局

```
┌──────────────┬──────────────────────────────────────┐
│  人才库浏览    │  🔍 智能搜索                         │
│  (现有功能)    │  ┌────┬─────┬────┐                 │
│               │  │ 本地│GitHub│论文 │  ← 三渠道      │
│               │  └────┴─────┴────┘                 │
│               │  [搜索框]                            │
│               │  [搜索结果]                          │
└──────────────┴──────────────────────────────────────┘
```

| Tab 1：人才库浏览（现有） | Tab 2：智能搜索（新增） |
|--------------------------|------------------------|
| 论文/GitHub 双 tab 搜索 | 三子 Tab：本地/GitHub/论文 |
| 固定 22 分类浏览 | AI 驱动的自然语言搜索 |
| 现有 CandidateCard | 新 SmartSearchCard 组件 |
| 所有现有 API | 新 API `/api/search/natural` |
| **完全不动** | **全部新文件** |

### 2.2 核心搜索流程

Tab 2 内部有三个独立渠道，用户手动切换：

```
          ┌─────────────────────────────────────┐
          │  Tab 2: 🔍 智能搜索                   │
          │  ┌──────────┬──────────┬──────────┐  │
          │  │  本地库    │  GitHub  │  论文 S2  │  │  ← 用户手动切换
          │  └──────────┴──────────┴──────────┘  │
          │  [搜索框（共享，切换时不丢失输入）]        │
          │  [搜索结果]                            │
          └─────────────────────────────────────┘
```

每个渠道独立工作：

```
用户输入 "深圳 C++ 几何算法工程师"
  │
  ├─ Query Rewriter（LLM）
  │    输出: { vector_query, github_keywords[], s2_keywords[] }
  │    └─ 结果写入 query_cache 表（后续复用）
  │
  ├─ [本地库] → 向量搜索 candidate_profiles 表
  │
  ├─ [GitHub] → 用 github_keywords 调 GitHub Search API
  │              返回原始候选人数据
  │
  └─ [论文 S2] → 用 s2_keywords 调 S2 / arXiv API
                  返回论文 + 作者数据
```

关键设计点：
- **三渠道独立**，不互相影响，不加自动切换阈值
- **搜索框共享**：切换渠道时输入内容保留，但重新执行搜索
- **线上结果**只展示原始信息（name, bio, repos, links），不自动 enrich
- **用户勾选后**可手动触发 AI 评估

### 2.3 AI 评估流程

```
用户勾选 1 或多个候选人 → 点击"AI 评估"
  │
  ├─ 弹窗，自动预填:
  │   ├─ 搜索词（当前 Tab 2 搜索框内容）
  │   ├─ JD（自动带入 Tab 1 当前岗位的 JD，如有）
  │   ├─ 目标公司（自动带入 Tab 1 当前岗位的公司名）
  │   └─ 备注（用户可选填）
  │
  ├─ 调 LLM → 返回评估结果:
  │   { match_score, match_reason, match_tags, suggestion }
  │
  └─ 结果仅展示在卡片上（临时，不入库）
```

---

## 3. 数据库设计

### 3.1 新增表

#### `query_cache` — 搜索缓存

| 字段 | 类型 | 说明 |
|------|------|------|
| raw_query | TEXT PK | 用户原始输入 |
| expanded | JSON NOT NULL | LLM 输出：{vector_query, github_keywords[], s2_keywords[]} |
| hit_count | INTEGER DEFAULT 1 | 命中次数 |
| last_used | TIMESTAMPTZ | 最近使用时间 |
| created_at | TIMESTAMPTZ | 创建时间 |

#### `candidate_profiles` — 统一搜索索引

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID PK | |
| source_type | TEXT NOT NULL | `github` 或 `paper` |
| source_id | UUID NOT NULL | FK → github_authors.id 或 authors.id |
| profile_text | TEXT NOT NULL | 统一组织的文本（用于 embedding） |
| embedding | vector(1024) | 语义向量 |
| tags | TEXT[] DEFAULT '{}' | LLM enrich 打的技术标签 |
| enriched_at | TIMESTAMPTZ | 最近 enrich 时间 |
| created_at | TIMESTAMPTZ DEFAULT NOW() |
| UNIQUE(source_type, source_id) | 联合唯一 | 避免重复索引 |

索引：

```sql
CREATE INDEX idx_profiles_embedding ON candidate_profiles
    USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_profiles_tags ON candidate_profiles USING gin (tags);
```

### 3.2 已有表新增字段

#### `github_authors` 表追加字段

```sql
ALTER TABLE github_authors ADD COLUMN inferred_skills     TEXT[];
ALTER TABLE github_authors ADD COLUMN inferred_domain     TEXT;
ALTER TABLE github_authors ADD COLUMN experience_summary   TEXT;
ALTER TABLE github_authors ADD COLUMN seniority_estimate   TEXT;
ALTER TABLE github_authors ADD COLUMN inferred_tags        TEXT[];
ALTER TABLE github_authors ADD COLUMN profile_updated_at   TIMESTAMPTZ;
```

#### `authors` 表追加字段

```sql
ALTER TABLE authors ADD COLUMN inferred_skills   TEXT[];
ALTER TABLE authors ADD COLUMN inferred_domain   TEXT;
ALTER TABLE authors ADD COLUMN inferred_tags     TEXT[];
ALTER TABLE authors ADD COLUMN profile_updated_at TIMESTAMPTZ;
```

### 3.3 约束

- 所有 `ALTER TABLE` 只追加列，不删不改已有列
- 如果回退，只需 `DROP TABLE` 新表和 `ALTER TABLE DROP COLUMN` 新列
- 不影响任何现有查询

---

## 4. 文件清单

### 4.1 后端 — 只新增，不修改

```
backend/
├── api/
│   └── search_natural.py         ← 新增：三渠道搜索 + 评估 API 路由
├── services/
│   ├── query_rewriter.py         ← 新增：LLM 搜索词解析 + 缓存
│   ├── search_engine.py          ← 新增：三个独立渠道搜索方法
│   ├── vector_indexer.py         ← 新增：profile_text 入库索引
│   └── evaluator.py              ← 新增：AI 评估（不入库）
├── models/
│   └── database.py               ← 追加新表 ORM 模型（不改已有）
└── prompts/
    ├── query_rewrite_prompt.txt   ← 新增
    └── search_evaluate_prompt.txt ← 新增（基于 verify prompt 改造）
```

### 4.2 前端 — 只新增，不修改

```
frontend/
└── components/
    ├── SmartSearchBar.tsx         ← 新增：三渠道子 Tab + 共享搜索框
    ├── SmartSearchCard.tsx        ← 新增：区分本地/线上来源
    ├── SmartSearchResults.tsx     ← 新增：结果列表 + 分页
    └── EvaluateDialog.tsx         ← 新增：AI 评估弹窗（预填搜索词/JD/公司）
```

`app/page.tsx` 仅在 Tab 栏加一个新 Tab 入口，不改现有 Tab 代码。

---

## 5. 服务详细设计

### 5.1 `services/query_rewriter.py`

**职责**：LLM 将自然语言搜索词解析为结构化查询，结果缓存复用。

**内部函数**：

```python
async def rewrite_query(session, user_query: str) -> dict:
    """返回 { vector_query, github_keywords[], s2_keywords[] }"""
    # 1. 查缓存
    cached = await session.get(QueryCache, user_query)
    if cached:
        cached.hit_count += 1
        return cached.expanded
    
    # 2. 调 LLM
    prompt = QUERY_REWRITE_PROMPT.replace("{user_query}", user_query)
    result = await llm_service.generate_json(prompt)
    
    # 3. 写缓存
    cache = QueryCache(raw_query=user_query, expanded=result)
    session.add(cache)
    await session.commit()
    return result
```

**Prompt** `prompts/query_rewrite_prompt.txt`：

```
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

### 5.2 `services/search_engine.py`

**职责**：统一搜索入口，提供三个独立渠道的搜索方法。

```python
async def search_local(session, user_query: str) -> dict:
    """渠道：本地库 — 向量搜索 candidate_profiles"""
    expanded = await rewrite_query(session, user_query)
    query_vec = await embed_text(expanded["vector_query"])
    results = await vector_search_profiles(session, query_vec, limit=30)
    return {"results": results, "total": len(results)}


async def search_github(session, user_query: str) -> dict:
    """渠道：GitHub API — 实时搜索"""
    expanded = await rewrite_query(session, user_query)
    results = []
    for kw in expanded["github_keywords"]:
        github_results = await github_client.search_users(kw, max=10)
        results.extend(github_results)
    return {"results": deduplicate(results), "total": len(results)}


async def search_s2(session, user_query: str) -> dict:
    """渠道：论文 S2 — 实时搜索"""
    expanded = await rewrite_query(session, user_query)
    results = []
    for kw in expanded["s2_keywords"]:
        s2_results = await s2_client.search_papers(kw, max=10)
        results.extend(s2_results)
    return {"results": deduplicate(results), "total": len(results)}
```

**本地向量搜索** `vector_search_profiles()`：

```python
async def vector_search_profiles(session, embedding, limit=30, tag_filter=None):
    emb_str = "[" + ",".join(str(v) for v in embedding) + "]"
    where_tag = " AND tags @> :tag" if tag_filter else ""
    rows = await session.execute(text(f"""
        SELECT cp.id, cp.source_type, cp.source_id, cp.profile_text, cp.tags,
               1 - (cp.embedding <=> '{emb_str}'::vector) AS similarity
        FROM candidate_profiles cp
        WHERE cp.embedding IS NOT NULL{where_tag}
        ORDER BY similarity DESC
        LIMIT :lim
    """), {"lim": limit, "tag": tag_filter})
    return [row_to_dict(r) for r in rows.all()]
```

### 5.3 `services/evaluator.py`

**职责**：对用户勾选的候选人进行 AI 评估，只返回结果不留库。参考 `github_verifier.py` 的结构，去掉子类别依赖。

**输入**：候选人的原始数据 + 搜索词 + 可选 JD + 可选目标公司 + 可选备注

**输出**：`{ match_score, match_reason, match_tags, suggestion }`

```python
async def evaluate_candidates(candidates: list[dict], search_query: str,
                              jd: str = "", company: str = "", note: str = "") -> list[dict]:
    """
    candidates: [{source_type, source_id, raw_data}]
    returns: [{candidate_id, match_score, match_reason, match_tags, suggestion}]
    结果不入库，仅返回给前端展示。
    """
    results = []
    for c in candidates:
        candidate_text = _build_candidate_text(c)
        prompt = EVALUATE_PROMPT_TEMPLATE.replace("{{search_query}}", search_query)
        prompt = prompt.replace("{{jd}}", jd or "未提供")
        prompt = prompt.replace("{{company}}", company or "未提供")
        prompt = prompt.replace("{{note}}", note or "未提供")
        prompt = prompt.replace("{{candidate_data}}", candidate_text)

        raw = await llm_service.generate_text(prompt)
        parsed = _parse_evaluation_response(raw)

        results.append({
            "candidate_id": c["source_id"],
            "match_score": parsed.get("match_score", 0),
            "match_reason": parsed.get("match_reason", ""),
            "match_tags": parsed.get("match_tags", []),
            "suggestion": parsed.get("suggestion", "maybe")
        })

    return results
```

**Prompt** `prompts/search_evaluate_prompt.txt`（基于现有 `github_verify_prompt.txt` 改造，去掉 sub_category）：

```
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
  "suggestion": "recommended"     // recommended / maybe / not_match
}

E - Execution
1. 优先基于候选人的 GitHub 仓库描述、Bio、论文标题等文本判断。
2. 如果信息极少，在 match_reason 中注明"信息不足以判断"。
3. match_reason 必须引用原文中的具体词汇。
4. match_tags 提取具体的技术标签（如 "Kubernetes" 而非 "云原生"）。

=== 输入数据 ===

搜索需求：
- 搜索词：{{search_query}}
- JD：{{jd}}
- 目标公司：{{company}}
- 备注：{{note}}

候选人数据：
{{candidate_data}}
```

### 5.4 `services/vector_indexer.py`

**职责**：profile_text 组织 + 向量生成 + 写入 candidate_profiles 表。

**profile_text 组织规则**：

```python
def build_profile_text(source_type: str, data: dict) -> str:
    """
    将结构化候选人数据转为统一的自然语言文本。
    每行一个字段，格式: 字段名|字段值
    embedding 模型可以直接理解这种结构化文本的语义。
    """
    if source_type == "github":
        return _build_github_text(data)
    elif source_type == "paper":
        return _build_paper_text(data)
    else:
        raise ValueError(f"Unknown source_type: {source_type}")


def _build_github_text(d: dict) -> str:
    parts = []
    if d.get("name"):           parts.append(f"name|{d['name']}")
    if d.get("github_username"):parts.append(f"github|{d['github_username']}")
    if d.get("company"):        parts.append(f"company|{d['company']}")
    if d.get("bio"):            parts.append(f"bio|{d['bio']}")
    if d.get("location"):       parts.append(f"location|{d['location']}")
    
    repos = d.get("repos", {})
    repo_texts = []
    for name, info in repos.items():
        desc = info.get("description", "")
        stars = info.get("stars", 0)
        if desc:
            repo_texts.append(f"{name}: {desc} ({stars}★)")
        else:
            repo_texts.append(f"{name}")
    if repo_texts:
        parts.append(f"repos|{' / '.join(repo_texts[:5])}")
    
    # LLM enriched 数据
    if d.get("inferred_domain"):   parts.append(f"domain|{d['inferred_domain']}")
    if d.get("inferred_skills"):   parts.append(f"skills|{', '.join(d['inferred_skills'])}")
    if d.get("experience_summary"):parts.append(f"summary|{d['experience_summary']}")
    
    return "\n".join(parts)


def _build_paper_text(d: dict) -> str:
    parts = []
    if d.get("name"):          parts.append(f"name|{d['name']}")
    if d.get("affiliation"):   parts.append(f"affiliation|{d['affiliation']}")
    if d.get("keywords"):      parts.append(f"keywords|{', '.join(d['keywords'])}")
    
    papers = d.get("papers", [])
    paper_texts = []
    for p in papers[:5]:
        title = p.get("title", "")
        year = p.get("year", "")
        cites = p.get("citation_count", 0)
        if year:
            paper_texts.append(f"{title} ({year}, {cites} cites)")
        else:
            paper_texts.append(f"{title}")
    if paper_texts:
        parts.append(f"papers|{' / '.join(paper_texts)}")
    
    return "\n".join(parts)
```

**示例输出**：

GitHub 人选：
```
name|张先生
github|zhangsan-dev
company|字节跳动
bio|Infrastructure engineer, Envoy maintainer
location|深圳
repos|envoyproxy/envoy: Cloud-native proxy (25000★) / kubernetes/ingress-nginx: Ingress controller for K8s (18000★)
domain|Cloud Infrastructure
skills|Kubernetes, Envoy
summary|Envoy proxy 核心维护者，Kubernetes ingress 控制器贡献者
```

论文作者：
```
name|李四
affiliation|华中科技大学
keywords|计算几何, mesh generation, CAD/CAM
papers|A Novel Mesh Generation Algorithm (2020, 50 cites) / Efficient Boolean Operations on B-Rep Solids (2022, 30 cites)
```

---

## 6. API 设计

### 6.1 `POST /api/search/{channel}` — 三渠道搜索

```json
// Request — 三个渠道共享同一套入参格式
// POST /api/search/local
// POST /api/search/github
// POST /api/search/s2
{
  "query": "深圳 C++ 几何算法工程师"
}

// Response（本地渠道）
{
  "channel": "local",
  "results": [
    {
      "id": "uuid",
      "source": "github",
      "source_id": "uuid",
      "name": "张先生",
      "tags": ["infrastructure", "kubernetes"],
      "similarity": 0.87,
      "links": {
        "github": "https://github.com/zhangsan-dev"
      }
    }
  ],
  "stats": { "total": 12 }
}

// Response（GitHub 渠道 — 无相似度，有原始链接）
{
  "channel": "github",
  "results": [
    {
      "id": "external_xxx",
      "source": "github",
      "source_id": null,           // 未入库，无 source_id
      "name": "王五",
      "company": "ByteDance",
      "bio": "Infra engineer",
      "repo_names": ["envoyproxy/envoy"],
      "tags": [],
      "links": {
        "github": "https://github.com/wangwu"
      }
    }
  ],
  "stats": { "total": 8 }
}

// Response（论文 S2 渠道）
{
  "channel": "s2",
  "results": [
    {
      "id": "external_yyy",
      "source": "paper",
      "name": "李四",
      "institution": "华中科技大学",
      "keywords": ["计算几何", "mesh generation"],
      "links": {
        "s2": "https://semanticscholar.org/author/xxx"
      }
    }
  ],
  "stats": { "total": 15 }
}
```

### 6.2 `POST /api/search/evaluate` — AI 评估（手动触发）

```json
// Request
{
  "candidates": [
    {"source": "github", "source_id": null, "raw_data": {"name": "王五", "bio": "..."}},
    {"source": "github", "source_id": "uuid"}
  ],
  "search_query": "深圳 C++ 几何算法工程师",
  "jd": "负责CAD内核算法开发...",
  "company": "嘉立创",
  "note": "期望深圳"
}

// Response（不入库，仅本次会话展示）
{
  "results": [
    {
      "candidate_id": "uuid",
      "match_score": 85,
      "match_reason": "3年CAD内核开发经验，熟悉OCC几何库，参与过中望ZW3D建模模块开发",
      "match_tags": ["几何内核", "CAD", "C++"],
      "suggestion": "recommended"
    }
  ]
}
```

### 6.3 `GET /api/search/history` — 搜索历史

```json
// Response
{
  "history": [
    {
      "query": "深圳 C++ 几何算法工程师",
      "mode": "hybrid",
      "result_count": 15,
      "created_at": "2026-06-01T10:00:00Z"
    }
  ]
}
```

---

## 7. 前端组件设计

### 7.1 `SmartSearchBar.tsx`

- 大输入框，placeholder: "描述你想找的人，如：深圳 C++ 几何算法工程师"
- 三渠道子 Tab 切按钮：`[本地库] [GitHub] [论文 S2]`
- 共享搜索框（切换子 Tab 时保留输入内容）
- 回车或点击搜索按钮触发

### 7.2 `SmartSearchCard.tsx`

本地库来源：
```
┌──────────────────────────────────────┐
│ 张先生          [GitHub]   📊 相似度 87% │
│ ───────────────────────────────────── │
│ 字节跳动 · Infrastructure engineer   │
│                                      │
│ 🔖 infrastructure  kubernetes  envoy  │
│                                      │
│ [查看GitHub] [✓ 勾选]                 │
└──────────────────────────────────────┘
```

GitHub/论文线上来源（无相似度，有外部链接）：
```
┌──────────────────────────────────────┐
│ 王五          [GitHub 线上]           │
│ ───────────────────────────────────── │
│ ByteDance · Infra engineer           │
│ Repos: envoyproxy/envoy              │
│                                      │
│ [打开GitHub] [✓ 勾选]                │
└──────────────────────────────────────┘
```

### 7.3 AI 评估弹窗

```
用户勾选候选人后点击"AI 评估" → 弹出:
┌──────────────────────────────────────┐
│  AI 评估                              │
│                                      │
│  评估依据:                            │
│  搜索词: 深圳 C++ 几何算法工程师        │  ← 自动预填
│  JD:     ＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿  │  ← 自动带 Tab 1 岗位 JD
│  公司:   嘉立创                        │  ← 自动带 Tab 1 公司名
│  备注:   ＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿  │  ← 可选填
│                                      │
│  已选: 3 位候选人                      │
│                                      │
│  [取消]          [开始评估]            │
└──────────────────────────────────────┘

评估完成后，卡片下方展开显示结果:
┌──────────────────────────────────────┐
│  ✅ AI 评估结果                        │
│  匹配度: 85/100  建议: 推荐 ✓         │
│  理由: 3年CAD内核经验，熟悉OCC几何库    │
│  标签: 几何内核  CAD  C++             │
└──────────────────────────────────────┘
```

### 7.4 `SmartSearchResults.tsx`

- 结果统计：`本地库: 找到 12 人`
- 结果列表，每个条目用 SmartSearchCard
- 分页
- 批量操作栏：勾选后出现「AI 评估」「导出」按钮
- 评估结果展示在卡片展开区域（临时，刷新即消失）

---

## 8. 实施计划

### Phase 0：脚手架（半天）

| 任务 | 文件 |
|------|------|
| 数据库迁移脚本（建新表 + 追加列） | `backend/scripts/migration_v2.py` |
| 新 API 路由注册 | `backend/api/search_natural.py`（空路由） |
| 前端加空的 Tab 2 入口 + 三子 Tab | `frontend/app/page.tsx` |

### Phase 1：数据 backfill（1 天）

| 任务 | 文件 |
|------|------|
| 写 backfill 脚本：现有 github_authors → candidate_profiles | `backend/scripts/backfill_profiles.py` |
| 写 backfill 脚本：现有 authors → candidate_profiles | 同上 |
| 验证向量搜索本地库 |

### Phase 2：核心服务（1.5 天）

| 任务 | 文件 |
|------|------|
| `query_rewriter.py` + `query_rewrite_prompt.txt` | 缓存复用逻辑 |
| `vector_indexer.py` | profile_text 组织 + embedding 生成 |
| `search_engine.py` | 三个独立渠道方法（search_local / search_github / search_s2） |

### Phase 3：评估服务（1 天）

| 任务 | 文件 |
|------|------|
| `evaluator.py` + `search_evaluate_prompt.txt` | 基于 verify prompt 改造，去掉子类别 |
| `POST /api/search/evaluate` 路由 | 单个和批量评估 |
| **评估结果仅返回前端，不入库** | |

### Phase 4：前端 Tab 2（2 天）

| 任务 | 文件 |
|------|------|
| SmartSearchBar | 三渠道子 Tab + 共享搜索框 |
| SmartSearchCard | 区分本地/线上来源样式 |
| AI 评估弹窗 | 预填搜索词+JD+公司 |
| SmartSearchResults | 结果列表 + 分页 + 勾选 + 评估展示 |
| 三个搜索 API 路由联调 | `/api/search/local` `/api/search/github` `/api/search/s2` |

### Phase 5：测试 + 联调（1 天）

| 任务 |
|------|
| Tab 1 回归测试（确保零影响） |
| Tab 2 三渠道搜索测试 |
| AI 评估功能测试 |
| 边界情况处理（无结果、API 超时、线上搜索限流等） |

### 总工期：约 6-7 天

---

## 9. 回退策略

| 场景 | 操作 |
|------|------|
| Tab 2 有 bug 影响用户体验 | 隐藏 Tab 2 按钮，Tab 1 完全不受影响 |
| 新表数据异常 | DROP TABLE candidate_profiles / query_cache |
| 新字段导致已有查询慢 | DROP COLUMN 新增列 |
| 完全回退 | 删除所有新增文件 + 回滚迁移 |

---

## 10. 与现有系统的关系

| 现有系统 | 关系 |
|---------|------|
| 自动寻访机器人（猎聘 RPA） | 互补。TalentMap 负责论文+GitHub 数据，RPA 负责猎聘数据。双渠道覆盖。 |
| 人才库浏览（Tab 1） | 完全独立。Tab 2 不会修改 Tab 1 的任何代码或数据。 |
| 现有 GitHub 验证功能（Tab 1） | 保留不变。Tab 2 的评估功能使用新 API 和新 prompt，互不干扰。 |
| 现有邮件外联功能 | Tab 2 搜索到的人可以直接勾选 → 用现有 outreach API 发送邮件（跨 Tab 复用） |
| Tab 1 岗位/JD 信息 | Tab 2 评估弹窗可读取 Tab 1 当前岗位的公司名和 JD（只读，不修改） |
