# GitHub 仓库数据增强与人选评估优化

## 背景

当前 GitHub 爬取和验证流程中，大量有价值的 API 数据被丢弃：
- 仓库搜索返回了 `language` 和 `topics`，但只存了 `name`/`stars`/`description`
- commit 消息被完全丢弃（只提取了作者）
- 个人 GitHub 主页数据未充分利用
- 候选人自己的仓库从未爬取

## 目标

1. 补全仓库的 `language` 和 `topics` 字段
2. 建立独立的仓库表和人与项目的关联表，消除数据冗余
3. 在爬取时获取个人的 GitHub 主页数据（followers、账号年龄等）和个人仓库列表
4. 验证时用更丰富的数据做 LLM 评估
5. 新数据同步至 `candidate_embeddings.summary_text` 辅助搜索

---

## 架构

```
┌──────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  GitHub API  │────→│  爬取引擎        │────→│  github_repos    │
│   search     │     │  crawl_github.py │     │  (仓库主表)       │
│   commits    │     │                  │     ├──────────────────┤
│   users      │     │                  │────→│  github_author_  │
│   user/repos │     │                  │     │  repos (关联表)   │
└──────────────┘     └──────────────────┘     ├──────────────────┤
                            │                 │  github_authors  │
                            │                 │  (新增字段)       │
                            │                 └──────────────────┘
                            ▼
                    ┌──────────────────┐
                    │  验证引擎         │
                    │  github_verifier │
                    │  .py             │
                    │  从新表读取数据   │
                    └──────────────────┘
```

---

## 第一期（P0）— 补 language/topics

### 目标
最小成本补全仓库的 `language` 和 `topics` 字段，让验证和向量搜索立刻受益。

### 改动

**`services/github_client.py`**

```python
# search_repos 返回值追加字段
return [{
    "full_name": r["full_name"],
    "name": r["name"],
    "owner": r["owner"]["login"],
    "stars": r["stargazers_count"],
    "description": r.get("description", ""),
    "html_url": r["html_url"],
+   "language": r.get("language"),         # ← 新增
+   "topics": r.get("topics", []),          # ← 新增
} for r in data.get("items", [])]
```

**`api/crawl_github.py`**

`repo_info` 字典加 `language` 和 `topics`：

```python
repo_info = {
    repo["full_name"]: {
        "description": repo.get("description") or "",
        "stars": repo["stars"],
        "html_url": repo["html_url"],
+       "language": repo.get("language"),   # ← 新增
+       "topics": repo.get("topics", []),    # ← 新增
    }
}
```

**`services/backfill_service.py` + `scripts/backfill_candidate_embeddings.py`**

`_build_github_summary` 遍历 repos 时取 `language`/`topics`，加入 `Tags:` 部分：

```python
if repos:
    items = []
    for rname, info in list(repos.items())[:10]:
        desc = (info.get("description") or "")[:100]
        stars = info.get("stars") or 0
+       lang = info.get("language") or ""
+       topics = info.get("topics") or []
+       suffix = f" [{lang}]" if lang else ""
+       if topics:
+           suffix += f" ({', '.join(topics[:5])})"
+       items.append(f"{rname} ★{stars}{suffix} — {desc}")
    parts.append(f" Repos: {'; '.join(items)}.")
```

### 影响

| 影响面 | 说明 |
|--------|------|
| 验证 LLM 评估 | ✅ 收到 language/topics，判断技术栈更准 |
| `summary_text` 向量搜索 | ✅ `Tags:` 中包含 language/topics 词 |
| ILIKE 搜索 | ✅ `repos::text ILIKE` 原样包含新字段 |
| 前端展示 | ✅ 卡片 repo 行自动显示 language |

---

## 第二期（P1）— 新表 + 个人数据

### 新表结构

**`github_repos` — 仓库主表**

```sql
CREATE TABLE github_repos (
    repo_full_name TEXT PRIMARY KEY,       -- "tensorflow/tensorflow"
    name TEXT NOT NULL,
    owner TEXT NOT NULL,
    description TEXT,
    language TEXT,                          -- 主语言 "Python"
    topics TEXT[],                          -- 话题标签 ["nlp","pytorch"]
    stars INTEGER,
    html_url TEXT,
    fork BOOLEAN DEFAULT FALSE,
    pushed_at TIMESTAMPTZ,                 -- 最近推送时间
    crawled_at TIMESTAMPTZ DEFAULT NOW()
);
```

**`github_author_repos` — 人与项目关联表**

```sql
CREATE TABLE github_author_repos (
    author_id UUID REFERENCES github_authors(id) ON DELETE CASCADE,
    repo_full_name TEXT REFERENCES github_repos(repo_full_name),
    is_own BOOLEAN DEFAULT FALSE,          -- true=个人项目 false=贡献项目
    commit_count INTEGER DEFAULT 0,        -- 此人在该项目的 commit 数
    recent_commits TEXT[],                 -- 最近 3 条 commit 消息
    first_commit_at TIMESTAMPTZ,
    last_commit_at TIMESTAMPTZ,
    PRIMARY KEY (author_id, repo_full_name)
);
```

### `github_authors` 新增字段

```sql
ALTER TABLE github_authors ADD COLUMN followers INTEGER DEFAULT 0;
ALTER TABLE github_authors ADD COLUMN public_repos INTEGER DEFAULT 0;
ALTER TABLE github_authors ADD COLUMN hireable BOOLEAN DEFAULT NULL;
ALTER TABLE github_authors ADD COLUMN account_created_at TIMESTAMPTZ;
ALTER TABLE github_authors ADD COLUMN twitter_username TEXT;
```

### 爬取流程变更

```
启动爬取 search_repos(q)
  │
  ├─ 对于每个 repo：
  │    ├─ INSERT INTO github_repos ON CONFLICT DO NOTHING
  │    ├─ 遍历 commits
  │    │    └─ 发现新作者时：
  │    │         ├─ INSERT INTO github_authors（含 profile 数据）
  │    │         ├─ INSERT INTO github_author_repos（commit_count + 最近 3 条消息）
  │    │         └─ 调用 get_user_repos(username) 取个人仓库
  │    │              └─ 取 top 5 个，INSERT INTO github_repos + github_author_repos (is_own=true)
  │    └─ 已存在作者时：
  │         └─ UPDATE github_author_repos（更新 commit_count + 消息）
  │
  └─ 同时写入旧的 github_authors.repos JSON（向后兼容）
```

### 数据获取策略

| 数据 | API 调用 | 频率 | 说明 |
|------|---------|------|------|
| 当前 repo 的 language/topics | **0**（已有数据补齐） | 每次 | 搜索结果已含，补存即可 |
| 其他贡献项目详情 | **0**（不额外调 API） | 从不 | 命中 `github_repos` 缓存就用，没有就跳过 |
| 个人仓库 top 5 | **1 次/新候选人** | 发现新人时 | `GET /users/{username}/repos` |
| 个人主页数据 | **0**（已有 `get_user_profile`） | 每次 | followers 等字段之前已返回但未存 |

### 验证时 LLM 收到的数据

`github_verifier.py` 的 `_build_candidate_text` 改为从新表读取：

```
候选人抓取数据：
姓名：Yi Wang
GitHub个人主页：wangyi · 750 followers · 24 个公开仓库 · 2015年加入
公司：Intel
地点：Beijing

个人项目（is_own=true）：
  - wangyi/kernel-optimizer ★128 (Python, topics: gpu, cuda)
    描述：CUDA kernel optimization library for LLM inference
    最近commit：Add FlashAttention v2 kernel (2026-03-01)

贡献项目（is_own=false）：
  - huggingface/transformers ★161k (Python, topics: nlp, pytorch, transformer)
    描述：Transformers: state-of-the-art ML models...
    最近commit：Optimize attention for H100 (2026-02-20)
                 Fix distributed checkpoint (2026-02-15)
  - pytorch/pytorch ★85k (C++, topics: deep-learning, ml)
    描述：Tensors and dynamic neural networks
```

### 向量表同步

`summary_text` 的 `Tags:` 会自动包含 `language` 和 `topics`，无需额外改动。

已有数据的回填：验证完成后跑 `backfill_candidate_embeddings.py` 即可（`summary_tsv` 是 GENERATED ALWAYS 自动更新）。

---

## 第三期（P2）— 前端展示

### 卡片新增内容

```
┌─────────────────────────────────────────────┐
│  ☑ Yi Wang                                   │
│  ✉️ yi.wang@intel.com                        │
│  🐙 wangyi  👥 750 followers                 │
│  🏢 Intel                                    │
│  📍 Beijing                                  │
│  Bio: ...                                     │
│                                              │
│  📦 个人项目（3）                              │
│    kernel-optimizer ★128  [Python] [CUDA]    │
│    nlp-tools ★45  [Python] [NLP]             │
│                                              │
│  📦 贡献项目（5）                              │
│    huggingface/transformers ★161k [Python]    │
│    pytorch/pytorch ★85k [C++] [ML]            │
│                                              │
│  ✅ AI 验证通过 · 匹配度 85/100               │
│  Tags: [CUDA] [分布式训练] [算子优化] ...     │
└─────────────────────────────────────────────┘
```

### 改动文件

| 文件 | 改动 |
|------|------|
| `frontend/lib/types.ts` | `GithubCandidate` 加 `followers`、`public_repos`、`account_created_at` |
| `frontend/components/GithubCandidateCard.tsx` | 展示个人项目区域、language 标签、followers |

---

## 执行顺序

```
P0（最小改动，立即见效）
  ├─ github_client.py       — search_repos 补 language/topics
  ├─ crawl_github.py        — repo_info 补字段 + _build_github_summary 适配
  ├─ backfill_service.py    — _build_github_summary 遍历 repos 取新字段
  └─ backfill_candidate_embeddings.py — 同上
  │
P1（核心改造）
  ├─ models/database.py     — 新表 + 新增字段
  ├─ crawl_github.py        — 写新表 + 个人仓库 + profile 数据
  ├─ github_client.py       — get_user_repos()
  ├─ verify_github.py       — 验证时传新表数据
  ├─ github_verifier.py     — _build_candidate_text 增强
  ├─ backfill_service.py    — 适配新表查询
  └─ companies.py           — 同步 skill_tags + llm_score
  │
P2（前端）
  ├─ types.ts               — 新字段
  └─ GithubCandidateCard.tsx — UI
```
