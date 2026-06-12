# GitHub Commits API 候选人挖掘 — 设计文档

> 版本: v1.0  
> 最后更新: 2026-05-28  
> 状态: 待实现

## 1. 概述
通过 GitHub Commits API 从仓库 commit 历史中提取开发者邮箱，作为继 S2 论文搜索、arXiv PDF 邮箱提取之后的第三级候选人挖掘手段。

与论文系统独立运行，数据存在独立表 `github_authors`，后续通过 email 桥接与 `authors` 表关联。

## 2. 数据模型

### 2.1 `github_authors`
```sql
CREATE TABLE github_authors (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           TEXT NOT NULL,
    name            TEXT,
    github_id       INTEGER,
    github_username TEXT,
    github_url      TEXT,
    avatar_url      TEXT,
    company         TEXT,
    blog            TEXT,
    location        TEXT,
    bio             TEXT,
    search_query    TEXT NOT NULL,
    search_mode     TEXT NOT NULL,
    repo_names      TEXT[] DEFAULT '{}',
    commit_count    INTEGER DEFAULT 0,
    first_seen      TIMESTAMPTZ DEFAULT NOW(),
    last_updated    TIMESTAMPTZ DEFAULT NOW(),
    raw_data        JSONB DEFAULT '{}'
);
CREATE UNIQUE INDEX idx_github_authors_email ON github_authors (email);
```

### 2.2 `github_repo_state`
```sql
CREATE TABLE github_repo_state (
    repo_full_name  TEXT PRIMARY KEY,
    newest_sha      TEXT,
    oldest_sha      TEXT,
    oldest_date     TIMESTAMPTZ,
    processed_count INTEGER DEFAULT 0,
    last_checked    TIMESTAMPTZ DEFAULT NOW()
);
```

### 2.3 `github_search_history`
```sql
CREATE TABLE github_search_history (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    search_query     TEXT NOT NULL,
    search_mode      TEXT NOT NULL,
    repos_found      INTEGER DEFAULT 0,
    repos_skipped    INTEGER DEFAULT 0,
    people_new       INTEGER DEFAULT 0,
    people_total     INTEGER DEFAULT 0,
    duration_seconds REAL DEFAULT 0,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);
```

## 3. API 设计

### 3.1 触发搜索
```
POST /api/crawl/github
{
    "query": "reinforcement learning",
    "search_mode": "topic",
    "max_people": 10,
    "max_repos": 50,
    "max_commits": 100,
    "min_stars": 0,
    "commit_since": null,
    "commit_until": null,
    "skip_searched": true
}
```

### 3.2 搜索候选⼈
```
POST /api/github/search
{
    "query": "reinforcement learning",
    "page": 1,
    "page_size": 20,
    "sort_by": "commit_count",
    "has_contact": true,
    "company": null,
    "location": null,
    "search_mode": null
}
```

## 4. 后端架构

### 4.1 新增文件
| 文件 | 职责 |
|------|------|
| `services/github_client.py` | GitHub API 调用封装 |
| `api/crawl_github.py` | 路由 + 后台任务 |
| `api/search_github.py` | 搜索路由 |
| `models/github_models.py` | SQLAlchemy 模型 |

### 4.2 增量逻辑
首次 -> fetch commits -> 处理 N 个 -> 记录 newest_sha/oldest_date  
再次 -> 检查最新 SHA -> 处理新 push -> ?until=oldest_date 续传

## 5. 前端改动
- Tab 切换: "全部 | 学术论文 | GitHub"
- GithubCandidateCard.tsx 组件
- 特有筛选: 公司/地点/有联系方式

## 6. 关联
```sql
CREATE TABLE author_github_links (
    author_id        UUID REFERENCES authors(id),
    github_author_id UUID REFERENCES github_authors(id),
    matched_by       TEXT DEFAULT 'email',
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(author_id, github_author_id)
);
```

## 7. 配置
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
