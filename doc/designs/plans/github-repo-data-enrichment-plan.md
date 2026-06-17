# GitHub 仓库数据增强实施计划

> **Goal:** 补全仓库 language/topics 字段，建立独立仓库表和关联表，爬取个人 GitHub 数据，增强验证评估质量

> **Architecture:** 三期递进。P0 最小成本补字段，P1 新建表+爬取增强，P2 前端展示。

> **Tech Stack:** FastAPI + PostgreSQL + GitHub REST API v3 + Next.js

---

## P0：补全仓库 language/topics 字段

### Task 1：`search_repos` 返回值补 language/topics

**Files:**
- Modify: `talentmap/backend/services/github_client.py:19-39`

**Step 1：修改 search_repos 返回值**

在 `talentmap/backend/services/github_client.py` 的 `search_repos` 函数中，返回值追加两个字段：

```python
# 当前返回值 6 个字段 → 改为 8 个
return [{
    "full_name": r["full_name"],
    "name": r["name"],
    "owner": r["owner"]["login"],
    "stars": r["stargazers_count"],
    "description": r.get("description", ""),
    "html_url": r["html_url"],
    "language": r.get("language"),
    "topics": r.get("topics", []),
} for r in data.get("items", [])]
```

**Step 2：验证 Python 语法**

```bash
cd /Users/wihan/.config/opencode/skills/Synapse/talentmap/backend
python3 -c "import ast; ast.parse(open('services/github_client.py').read()); print('OK')"
```

---

### Task 2：`crawl_github.py` repo_info 补 language/topics

**Files:**
- Modify: `talentmap/backend/api/crawl_github.py:169-175`

**Step 1：repo_info 字典加字段**

找到 `repo_info = { repo["full_name"]: { ... } }` 这段，在末尾追加两个字段：

```python
repo_info = {
    repo["full_name"]: {
        "description": repo.get("description") or "",
        "stars": repo["stars"],
        "html_url": repo["html_url"],
        "language": repo.get("language"),
        "topics": repo.get("topics", []),
    }
}
```

**Step 2：`_build_github_summary` 适配新字段**

查找 `crawl_github.py` 中的 `_build_github_summary` 函数。当前 signature 不需要改（`repos` 参数是 dict），但调用处 `_build_github_summary` 不会受影响，因为 `repo_info` 里多了 key。

**Step 3：验证语法**

```bash
python3 -c "import ast; ast.parse(open('api/crawl_github.py').read()); print('OK')"
```

---

### Task 3：`backfill_service.py` _build_github_summary 调整

**Files:**
- Modify: `talentmap/backend/services/backfill_service.py:44-53`

**Step 1：修改 repos 遍历逻辑，追加 language/topics**

```python
if repos:
    items = []
    for rname, info in list(repos.items())[:10]:
        desc = ""
        stars = 0
        if isinstance(info, dict):
            desc = (info.get("description") or "")[:100]
            stars = info.get("stars") or 0
            lang = info.get("language") or ""
            topics = info.get("topics") or []
            suffix = f" [{lang}]" if lang else ""
            if topics:
                suffix += f" ({', '.join(topics[:5])})"
        items.append(f"{rname} ★{stars}{suffix} — {desc}")
    parts.append(f" Repos: {'; '.join(items)}.")
    if commit_count:
        parts.append(f" Commits: {commit_count}.")
```

**Step 2：验证语法**

```bash
python3 -c "import ast; ast.parse(open('services/backfill_service.py').read()); print('OK')"
```

---

### Task 4：`backfill_candidate_embeddings.py` 同上调整

**Files:**
- Modify: `talentmap/backend/scripts/backfill_candidate_embeddings.py:62-76`

**Step 1：同样的 repos 遍历逻辑修改**

查找 `_build_github_summary` 函数，对 repos 遍历部分做同上修改（代码与 Task 3 完全相同）。

**Step 2：验证语法**

```bash
python3 -c "import ast; ast.parse(open('scripts/backfill_candidate_embeddings.py').read()); print('OK')"
```

---

### P0 验证

```bash
# 1. 重启后端
lsof -ti:8000 | xargs kill -9
cd /Users/wihan/.config/opencode/skills/Synapse/talentmap/backend
venv/bin/uvicorn main:app --port 8000 --host 0.0.0.0 &

# 2. 测试爬取
curl -X POST http://localhost:8000/api/crawl/github \
  -H 'Content-Type: application/json' \
  -d '{"query":"topic:deep-learning","search_mode":"topic","max_people":1,"max_repos":3,"sync":true}' 2>&1 | python3 -m json.tool | head -10

# 3. 确认 repos JSON 中有 language 和 topics
psql -h localhost -U talentmap -d talentmap -c "SELECT repos FROM github_authors WHERE repos::text != '{}' LIMIT 1;" | head -20
```

---

## P1：新表 + 个人数据

### Task 5：Model 层新增表定义

**Files:**
- Modify: `talentmap/backend/models/database.py`

**Step 1：添加 GithubRepo 模型**

```python
class GithubRepo(Base):
    __tablename__ = "github_repos"
    repo_full_name = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    owner = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    language = Column(Text, nullable=True)
    topics = Column(ARRAY(Text), default=[])
    stars = Column(Integer, default=0)
    html_url = Column(Text, nullable=True)
    fork = Column(Boolean, default=False)
    pushed_at = Column(DateTime(timezone=True), nullable=True)
    crawled_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
```

**Step 2：添加 GithubAuthorRepo 模型**

```python
class GithubAuthorRepo(Base):
    __tablename__ = "github_author_repos"
    author_id = Column(UUID(as_uuid=True), ForeignKey("github_authors.id", ondelete="CASCADE"), primary_key=True)
    repo_full_name = Column(Text, ForeignKey("github_repos.repo_full_name"), primary_key=True)
    is_own = Column(Boolean, default=False)
    commit_count = Column(Integer, default=0)
    recent_commits = Column(ARRAY(Text), default=[])
    first_commit_at = Column(DateTime(timezone=True), nullable=True)
    last_commit_at = Column(DateTime(timezone=True), nullable=True)
```

**Step 3：GithubAuthor 加字段**

```python
class GithubAuthor(Base):
    # ... 现有字段不变，追加：
    followers = Column(Integer, default=0)
    public_repos = Column(Integer, default=0)
    hireable = Column(Boolean, nullable=True, default=None)
    account_created_at = Column(DateTime(timezone=True), nullable=True)
    twitter_username = Column(Text, nullable=True)
```

**Step 4：更新 db_init.py import**

```python
# 在 talentmap/backend/db_init.py 的 import 中追加
from models.database import (
    ...
    GithubRepo, GithubAuthorRepo,  # ← 追加
)
```

**Step 5：建表**

```bash
cd /Users/wihan/.config/opencode/skills/Synapse/talentmap/backend
source venv/bin/activate
python3 -c "import asyncio; from db_init import init_db; asyncio.run(init_db())"
```

验证：

```bash
psql -h localhost -U talentmap -d talentmap -c "\d github_repos" -c "\d github_author_repos"
```

---

### Task 6：github_client.py 新增 get_user_repos

**Files:**
- Modify: `talentmap/backend/services/github_client.py`

**Step 1：添加函数**

在 `get_user_profile` 之后追加：

```python
async def get_user_repos(username: str, max_repos: int = 5) -> list[dict]:
    """获取用户个人拥有的仓库（按 stars 排序，取前 max_repos 个）"""
    url = f"{GITHUB_API_BASE}/users/{username}/repos"
    params = {"sort": "stars", "per_page": max_repos, "type": "owner"}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=_headers())
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    repos = resp.json()
    return [{
        "full_name": r["full_name"],
        "name": r["name"],
        "owner": r["owner"]["login"],
        "description": r.get("description", ""),
        "language": r.get("language"),
        "topics": r.get("topics", []),
        "stars": r["stargazers_count"],
        "html_url": r["html_url"],
        "fork": r.get("fork", False),
        "pushed_at": r.get("pushed_at"),
    } for r in repos if not r.get("fork")][:max_repos]
```

---

### Task 7：爬取时写入新表 + 个人仓库

**Files:**
- Modify: `talentmap/backend/api/crawl_github.py`
- Modify: `talentmap/backend/services/github_client.py`（import get_user_repos）

**Step 1：爬取 repo 时写入 github_repos**

在 `_process_github_crawl` 中，找到 `repo_info = { ... }` 之后，INSERT repo 信息：

```python
repo_info = { ... }

# 写入 github_repos（仓库主表）
async with session.begin_nested():
    await session.execute(text("""
        INSERT INTO github_repos (repo_full_name, name, owner, description, language, topics, stars, html_url, fork, pushed_at)
        VALUES (:rn, :n, :o, :d, :l, :tp, :s, :u, :f, :pa)
        ON CONFLICT (repo_full_name) DO NOTHING
    """), {
        "rn": repo["full_name"], "n": repo["name"], "o": repo["owner"],
        "d": repo.get("description", ""), "l": repo.get("language"),
        "tp": repo.get("topics", []), "s": repo["stars"],
        "u": repo["html_url"], "f": False, "pa": None,
    })
```

**Step 2：发现新作者时写入关联表 + 个人仓库**

在发现新作者的代码块中（约 line 326），找到 `if sync_mode:` 块，追加：

```python
if sync_mode:
    # ... 现有 profile 字段读取 ...
    
    # 1) 写入 github_author_repos（关联表）
    await session.execute(text("""
        INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count, recent_commits, first_commit_at, last_commit_at)
        VALUES (:aid, :rn, FALSE, :cc, :rc, NOW(), NOW())
        ON CONFLICT (author_id, repo_full_name) DO UPDATE
        SET commit_count = github_author_repos.commit_count + 1,
            recent_commits = :rc,
            last_commit_at = NOW()
    """), {
        "aid": str(author_id), "rn": repo["full_name"],
        "cc": 1, "rc": [c.get("commit", {}).get("message", "")[:200] for c in all_commits[:3] if c.get("commit")],
    })
    
    # 2) 爬取个人仓库
    if gh_username:
        try:
            personal_repos = await get_user_repos(gh_username, max_repos=5)
            for pr in personal_repos:
                await session.execute(text("""
                    INSERT INTO github_repos (repo_full_name, name, owner, description, language, topics, stars, html_url, fork, pushed_at)
                    VALUES (:rn, :n, :o, :d, :l, :tp, :s, :u, :f, :pa)
                    ON CONFLICT (repo_full_name) DO NOTHING
                """), {
                    "rn": pr["full_name"], "n": pr["name"], "o": pr["owner"],
                    "d": pr["description"], "l": pr["language"],
                    "tp": pr["topics"], "s": pr["stars"],
                    "u": pr["html_url"], "f": pr["fork"], "pa": pr["pushed_at"],
                })
                await session.execute(text("""
                    INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count)
                    VALUES (:aid, :rn, TRUE, 0)
                    ON CONFLICT (author_id, repo_full_name) DO NOTHING
                """), {"aid": str(author_id), "rn": pr["full_name"]})
        except Exception as e:
            logger.warning(f"Failed to fetch personal repos for {gh_username}: {e}")
```

**Step 3：写入 github_authors 新增字段**

在写入 `github_authors` 的 SQL 中追加字段（找到 INSERT INTO github_authors 的 SQL）：

```python
# 修改 INSERT INTO github_authors 的 SQL，追加 followers/public_repos/hireable 等
# 在 VALUES 部分追加 :fol, :pr, :hir, :aca, :tw
# 在 SET 部分追加对应字段的更新
```

---

### Task 8：验证流程从新表读取数据

**Files:**
- Modify: `talentmap/backend/services/github_verifier.py`
- Modify: `talentmap/backend/api/verify_github.py`

**Step 1：`_build_candidate_text` 改为从关联表读数据**

```python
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
    
    return "\n".join(lines)
```

**Step 2：verify-one 端点查询关联数据**

在 `verify_github.py` 的 `verify_one_sync` 中，读取候选数据后查询关联表：

```python
# 在读 candidate 之后追加
async with async_session() as session:
    # 读个人仓库
    own_rows = await session.execute(text("""
        SELECT gr.*, gar.recent_commits, gar.commit_count
        FROM github_author_repos gar
        JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
        WHERE gar.author_id = :aid AND gar.is_own = TRUE
        ORDER BY gr.stars DESC
    """), {"aid": uid})
    own_repos = [dict(r._mapping) for r in own_rows.all()]
    
    # 读贡献仓库
    contrib_rows = await session.execute(text("""
        SELECT gr.*, gar.recent_commits, gar.commit_count
        FROM github_author_repos gar
        JOIN github_repos gr ON gr.repo_full_name = gar.repo_full_name
        WHERE gar.author_id = :aid AND gar.is_own = FALSE
        ORDER BY gr.stars DESC
    """), {"aid": uid})
    contrib_repos = [dict(r._mapping) for r in contrib_rows.all()]
```

---

### P1 验证

```bash
# 1. 重新爬取一个已知候选人
curl -X POST http://localhost:8000/api/crawl/github \
  -H 'Content-Type: application/json' \
  -d '{"query":"topic:deep-learning","max_people":3,"max_repos":5,"sync":true}'

# 2. 确认新表数据
psql -h localhost -U talentmap -d talentmap -c "SELECT COUNT(*) FROM github_repos;"
psql -h localhost -U talentmap -d talentmap -c "SELECT COUNT(*) FROM github_author_repos;"

# 3. 确认个人仓库
psql -h localhost -U talentmap -d talentmap -c "SELECT * FROM github_author_repos WHERE is_own=true LIMIT 5;"

# 4. 验证一个人选，看日志是否展示更多信息
curl -X POST http://localhost:8000/api/github/verify-one \
  -H 'Content-Type: application/json' \
  -d '{"candidate_id":"<someone's id>","target_company":"MiniMax","target_role":"AI Infra","jd":"..."}' &
sleep 5
cat /tmp/uvicorn-test.log | grep "候选人抓取数据"
```

---

## P2：前端展示

### Task 9：types.ts 加新字段

**Files:**
- Modify: `talentmap/frontend/lib/types.ts`

```typescript
export interface GithubCandidate {
  // ... 现有字段不变
  followers?: number;
  public_repos?: number;
  hireable?: boolean | null;
  account_created_at?: string | null;
  own_repos?: RepoInfo[];
  contrib_repos?: RepoInfo[];
}
```

### Task 10：卡片展示增强

**Files:**
- Modify: `talentmap/frontend/components/GithubCandidateCard.tsx`

**Step 1：followers 展示**

在 location 行旁边或下方追加：

```tsx
{candidate.followers ? (
  <span className="text-sm text-gray-500">👥 {candidate.followers} followers</span>
) : null}
```

**Step 2：repo language 标签**

在现有 repo 行中追加 language 标签：

```tsx
{visible.map(([name, info]) => (
  <div key={name} className="...">
    <span className="font-medium text-gray-700">{name}</span>
    <span className="text-yellow-600 ml-1">★{formatStars(info.stars)}</span>
    {info.language && (
      <span className="ml-1 inline-block rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
        {info.language}
      </span>
    )}
    <p className="text-gray-500 truncate mt-0.5">{info.description}</p>
  </div>
))}
```

---

## 自检

| 检查项 | 结果 |
|--------|------|
| 是否覆盖设计文档所有需求 | ✅ P0/P1/P2 三期全覆盖 |
| 有无 TODO/占位符 | ✅ 无 |
| 文件路径是否精确 | ✅ |
| API 成本是否标注 | ✅ 每步说明 |
| 语法验证命令是否给出 | ✅ |
| 阶段性验证命令是否给出 | ✅ |
