# GitHub Commits API 候选人挖掘 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 GitHub Commits API 独立爬取 + 搜索候选人功能。

**Architecture:** 独立表 `github_authors` + 仓库状态表 `github_repo_state`，后台任务通过 GitHub API 搜索仓库→获取 commits→提取邮箱→upsert 联系人，前端增加 Tab 切换和专门展示。

**Tech Stack:** Python httpx, FastAPI background tasks, PostgreSQL, React/Next.js

---

### Task 1: 数据模型 + 数据库初始化

**Files:**
- Modify: `models/database.py` — 添加 `GithubAuthor`, `GithubRepoState`, `GithubSearchHistory` ORM 模型

- [ ] **Step 1: 在 database.py 末尾添加三个模型**

```python
class GithubAuthor(Base):
    __tablename__ = "github_authors"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, nullable=False)
    name = Column(Text, nullable=True)
    github_id = Column(Integer, nullable=True)
    github_username = Column(Text, nullable=True)
    github_url = Column(Text, nullable=True)
    avatar_url = Column(Text, nullable=True)
    company = Column(Text, nullable=True)
    blog = Column(Text, nullable=True)
    location = Column(Text, nullable=True)
    bio = Column(Text, nullable=True)
    search_query = Column(Text, nullable=False)
    search_mode = Column(Text, nullable=False)
    repo_names = Column(ARRAY(Text), default=[])
    commit_count = Column(Integer, default=0)
    first_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    raw_data = Column(JSON, default={})
    __table_args__ = (UniqueConstraint("email"),)


class GithubRepoState(Base):
    __tablename__ = "github_repo_state"
    repo_full_name = Column(Text, primary_key=True)
    newest_sha = Column(Text, nullable=True)
    oldest_sha = Column(Text, nullable=True)
    oldest_date = Column(DateTime(timezone=True), nullable=True)
    processed_count = Column(Integer, default=0)
    last_checked = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class GithubSearchHistory(Base):
    __tablename__ = "github_search_history"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    search_query = Column(Text, nullable=False)
    search_mode = Column(Text, nullable=False)
    repos_found = Column(Integer, default=0)
    repos_skipped = Column(Integer, default=0)
    people_new = Column(Integer, default=0)
    people_total = Column(Integer, default=0)
    duration_seconds = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
```

- [ ] **Step 2: 在 db_init.py 的 imports 中添加三个新模型**

```python
from models.database import (
    Institution, Topic, Author, Paper, AuthorPaper,
    AuthorTopic, AuthorRelation, PaperCitation, SendJob,
    TalentCategory, PaperCategory, AuthorCategory, OutreachRecord,
    GithubAuthor, GithubRepoState, GithubSearchHistory,  # 新增
)
```

- [ ] **Step 3: 在 db_init.py 末尾添加建表 + 唯一索引 + 注释**

```python
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_github_authors_email
            ON github_authors (email)
        """))
    async with engine.begin() as conn:
        await conn.execute(text("COMMENT ON TABLE github_authors IS 'GitHub 来源的候选人表'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.email IS 'git config 邮箱（底层真实邮箱）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.name IS 'git config 名字'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.github_id IS 'GitHub 用户 ID'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.github_username IS 'GitHub 登录名'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.company IS '当前公司（GitHub profile）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.blog IS '个人博客/网站'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.location IS '地理位置'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.bio IS '个人简介'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.search_query IS '发现时的搜索关键词'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.search_mode IS '搜索模式 name/topic'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.repo_names IS '贡献过的仓库名列表'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.commit_count IS '累计 commit 数'"))
        await conn.execute(text("COMMENT ON TABLE github_repo_state IS 'GitHub 仓库处理状态（用于去重和增量续传）'"))
```

---

### Task 2: github_client.py — GitHub API 封装

**Files:**
- Create: `services/github_client.py`

- [ ] **Step 1: 创建 github_client.py**

```python
import asyncio
import logging
from typing import Optional
import httpx
from config import settings

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


def _headers() -> dict:
    h = {"Accept": "application/vnd.github.v3+json"}
    if settings.github_token:
        h["Authorization"] = f"Bearer {settings.github_token}"
    return h


async def search_repos(
    query: str,
    sort: str = "stars",
    order: str = "desc",
    per_page: int = 100,
    page: int = 1,
) -> list[dict]:
    url = f"{GITHUB_API_BASE}/search/repositories"
    params = {"q": query, "sort": sort, "order": order, "per_page": per_page, "page": page}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=_headers())
    resp.raise_for_status()
    data = resp.json()
    return [{
        "full_name": r["full_name"],
        "name": r["name"],
        "owner": r["owner"]["login"],
        "stars": r["stargazers_count"],
        "description": r.get("description", ""),
        "html_url": r["html_url"],
    } for r in data.get("items", [])]


async def get_repo_commits(
    owner: str,
    repo: str,
    per_page: int = 100,
    page: int = 1,
    since: Optional[str] = None,
    until: Optional[str] = None,
) -> list[dict]:
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits"
    params = {"per_page": per_page, "page": page}
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=_headers())
    if resp.status_code == 409:
        logger.warning(f"Empty repo {owner}/{repo}, skipping")
        return []
    resp.raise_for_status()
    return resp.json()


async def get_user_profile(username: str) -> Optional[dict]:
    url = f"{GITHUB_API_BASE}/users/{username}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=_headers())
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


def extract_commit_authors(commits: list[dict]) -> list[dict]:
    seen = set()
    results = []
    for c in commits:
        ca = c.get("commit", {}).get("author", {})
        email = (ca.get("email") or "").strip().lower()
        name = (ca.get("name") or "").strip()
        if not email or email in seen:
            continue
        seen.add(email)
        gh_author = c.get("author") or {}
        entry = {
            "email": email,
            "name": name,
            "github_username": gh_author.get("login"),
            "github_id": gh_author.get("id"),
            "avatar_url": gh_author.get("avatar_url"),
        }
        results.append(entry)
    return results
```

- [ ] **Step 2: 在 config.py 添加 github_token**

```python
    github_token: str = ""
```

---

### Task 3: crawl_github.py — 触发爬取 + 后台任务

**Files:**
- Create: `api/crawl_github.py`

- [ ] **Step 1: 创建 crawl_github.py**

```python
import uuid
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session
from services.github_client import search_repos, get_repo_commits, get_user_profile, extract_commit_authors

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/crawl/github", tags=["crawl_github"])


class GithubCrawlRequest(BaseModel):
    query: str = Field(..., min_length=2)
    search_mode: str = Field(default="topic", pattern="^(name|topic)$")
    max_people: int = Field(default=10, ge=1, le=500)
    max_repos: int = Field(default=50, ge=1, le=1000)
    max_commits: int = Field(default=100, ge=1, le=500)
    min_stars: int = Field(default=0, ge=0)
    commit_since: Optional[str] = None
    commit_until: Optional[str] = None
    skip_searched: bool = True


async def _upsert_github_author(session, email: str, name: Optional[str], gh_data: dict, query: str, search_mode: str, repo_name: str):
    result = await session.execute(text("SELECT id FROM github_authors WHERE email = :e"), {"e": email})
    row = result.fetchone()
    if row:
        await session.execute(text("""
            UPDATE github_authors SET
                name = COALESCE(NULLIF(:n, ''), name),
                github_username = COALESCE(:gu, github_username),
                github_id = COALESCE(:gi, github_id),
                avatar_url = COALESCE(:av, avatar_url),
                repo_names = CASE WHEN NOT (:rn = ANY(repo_names)) THEN array_append(repo_names, :rn) ELSE repo_names END,
                commit_count = commit_count + 1,
                last_updated = NOW()
            WHERE id = :id
        """), {"n": name or "", "gu": gh_data.get("github_username"), "gi": gh_data.get("github_id"),
               "av": gh_data.get("avatar_url"), "rn": repo_name, "id": row[0]})
        return False
    else:
        github_url = f"https://github.com/{gh_data['github_username']}" if gh_data.get("github_username") else None
        company = gh_data.get("company")
        blog = gh_data.get("blog")
        location = gh_data.get("location")
        bio = gh_data.get("bio")
        raw = gh_data.get("raw_data", {})
        await session.execute(text("""
            INSERT INTO github_authors (id, email, name, github_id, github_username, github_url,
                avatar_url, company, blog, location, bio, search_query, search_mode, repo_names, commit_count)
            VALUES (:id, :email, :name, :gi, :gu, :gurl, :av, :co, :bl, :loc, :bio, :sq, :sm, ARRAY[:rn], 1)
        """), {"id": uuid.uuid4(), "email": email, "n": name, "gi": gh_data.get("github_username") and gh_data["github_id"],
               "gu": gh_data.get("github_username"), "gurl": github_url, "av": gh_data.get("avatar_url"),
               "co": company, "bl": blog, "loc": location, "bio": bio, "sq": query, "sm": search_mode, "rn": repo_name})
        return True


async def _enrich_with_profile(session, entry: dict) -> dict:
    gu = entry.get("github_username")
    if not gu:
        return entry
    result = await session.execute(text("SELECT raw_data FROM github_authors WHERE github_username = :gu AND raw_data != '{}'::json LIMIT 1"), {"gu": gu})
    row = result.fetchone()
    if row:
        return entry
    try:
        profile = await get_user_profile(gu)
        if profile:
            entry["company"] = profile.get("company")
            entry["blog"] = profile.get("blog")
            entry["location"] = profile.get("location")
            entry["bio"] = profile.get("bio")
            entry["raw_data"] = profile
    except Exception as e:
        logger.warning(f"Profile fetch failed for {gu}: {e}")
    return entry


async def _process_github_crawl(query: str, search_mode: str, max_people: int, max_repos: int,
                                max_commits: int, min_stars: int, commit_since: Optional[str],
                                commit_until: Optional[str], skip_searched: bool):
    logger.info(f"Starting GitHub crawl: query={query}, mode={search_mode}")
    people_found = 0
    repos_checked = 0
    repos_skipped = 0
    page = 1

    while people_found < max_people and repos_checked < max_repos:
        results = await search_repos(query, page=page)
        if not results:
            break

        for repo in results:
            if repo["stars"] < min_stars:
                continue
            if repos_checked >= max_repos:
                break

            async with async_session() as session:
                state_row = await session.execute(
                    text("SELECT newest_sha, oldest_date FROM github_repo_state WHERE repo_full_name = :r"),
                    {"r": repo["full_name"]},
                )
                state = state_row.fetchone()

                if state and skip_searched:
                    # 检查是否有新 commit
                    try:
                        newest = await get_repo_commits(repo["owner"], repo["name"], per_page=1, page=1)
                        if newest and newest[0]["sha"] == state.newest_sha:
                            repos_skipped += 1
                            continue
                    except Exception:
                        pass

                # 获取 commits
                all_commits = []
                since_param = commit_since
                if state and state.oldest_date and skip_searched:
                    until_param = state.oldest_date.isoformat()
                else:
                    until_param = commit_until

                for p in range(1, 100):
                    try:
                        batch = await get_repo_commits(
                            repo["owner"], repo["name"],
                            per_page=100, page=p,
                            since=since_param, until=until_param,
                        )
                    except Exception as e:
                        logger.warning(f"Commits fetch failed for {repo['full_name']}: {e}")
                        break
                    if not batch:
                        break
                    all_commits.extend(batch)
                    if len(batch) < 100:
                        break
                    if len(all_commits) >= max_commits:
                        break

                if not all_commits:
                    repos_checked += 1
                    continue

                authors = extract_commit_authors(all_commits[:max_commits])
                found_in_repo = 0
                for entry in authors:
                    entry = await _enrich_with_profile(session, entry)
                    async with session.begin():
                        is_new = await _upsert_github_author(
                            session, entry["email"], entry["name"], entry,
                            query, search_mode, repo["full_name"],
                        )
                    if is_new:
                        people_found += 1
                        found_in_repo += 1

                # 更新 repo_state
                newest_sha = all_commits[0]["sha"]
                oldest = all_commits[-1]["commit"]["author"]["date"]
                await session.execute(text("""
                    INSERT INTO github_repo_state (repo_full_name, newest_sha, oldest_sha, oldest_date, processed_count, last_checked)
                    VALUES (:r, :ns, :os, :od, :cnt, NOW())
                    ON CONFLICT (repo_full_name) DO UPDATE SET
                        newest_sha = CASE WHEN :ns != github_repo_state.newest_sha THEN :ns ELSE github_repo_state.newest_sha END,
                        oldest_sha = :os,
                        oldest_date = CASE WHEN :od < github_repo_state.oldest_date OR github_repo_state.oldest_date IS NULL THEN :od ELSE github_repo_state.oldest_date END,
                        processed_count = github_repo_state.processed_count + :cnt,
                        last_checked = NOW()
                """), {"r": repo["full_name"], "ns": newest_sha, "os": oldest["sha"] if isinstance(oldest, dict) else None,
                       "od": oldest if isinstance(oldest, str) else None, "cnt": len(all_commits)})
                await session.commit()

            repos_checked += 1
            logger.info(f"  Repo {repo['full_name']}: {found_in_repo} people, total {people_found}/{max_people}")

        if repos_checked >= max_repos:
            break
        page += 1
        await asyncio.sleep(0.5)

    logger.info(f"GitHub crawl complete: {people_found} people, {repos_checked} repos, {repos_skipped} skipped")


@router.post("")
async def trigger_github_crawl(req: GithubCrawlRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_github_crawl,
        req.query, req.search_mode, req.max_people, req.max_repos,
        req.max_commits, req.min_stars, req.commit_since, req.commit_until,
        req.skip_searched,
    )
    return {
        "status": "running",
        "message": f"GitHub crawl started for query '{req.query}' (mode={req.search_mode})",
    }
```

---

### Task 4: search_github.py — 搜索 GitHub 候选人

**Files:**
- Create: `api/search_github.py`

- [ ] **Step 1: 创建 search_github.py**

```python
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import text, select
from sqlalchemy.orm import load_only
from models.base import async_session
from models.database import GithubAuthor

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/github", tags=["github_search"])


class GithubSearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort_by: str = Field(default="commit_count", pattern="^(commit_count|name)$")
    has_contact: bool = False
    search_mode: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None


def _build_where(req: GithubSearchRequest) -> tuple[str, dict]:
    clauses = []
    params: dict = {}
    if req.query.strip():
        clauses.append("(email ILIKE :q OR name ILIKE :q OR github_username ILIKE :q OR company ILIKE :q)")
        params["q"] = f"%{req.query.strip()}%"
    if req.search_mode:
        clauses.append("search_mode = :sm")
        params["sm"] = req.search_mode
    if req.company:
        clauses.append("company ILIKE :co")
        params["co"] = f"%{req.company}%"
    if req.location:
        clauses.append("location ILIKE :loc")
        params["loc"] = f"%{req.location}%"
    if req.has_contact:
        clauses.append("(email IS NOT NULL AND email != '' AND (blog IS NOT NULL AND blog != ''))")
    where = " AND ".join(clauses) if clauses else "TRUE"
    return where, params


@router.post("/search")
async def search_github(req: GithubSearchRequest):
    where, params = _build_where(req)
    offset = (req.page - 1) * req.page_size

    order = "commit_count DESC" if req.sort_by == "commit_count" else "name ASC"

    async with async_session() as session:
        count_result = await session.execute(text(f"SELECT COUNT(*) FROM github_authors WHERE {where}"), params)
        total = count_result.scalar() or 0

        rows = await session.execute(text(f"""
            SELECT id, email, name, github_id, github_username, github_url, avatar_url,
                   company, blog, location, bio, search_query, search_mode, repo_names, commit_count
            FROM github_authors
            WHERE {where}
            ORDER BY {order}
            LIMIT :lim OFFSET :off
        """), {**params, "lim": req.page_size, "off": offset})

        results = [{
            "id": str(r[0]),
            "email": r[1] or "",
            "name": r[2] or "",
            "github_id": r[3],
            "github_username": r[4] or "",
            "github_url": r[5] or "",
            "avatar_url": r[6] or "",
            "company": r[7] or "",
            "blog": r[8] or "",
            "location": r[9] or "",
            "bio": r[10] or "",
            "search_query": r[11] or "",
            "search_mode": r[12] or "",
            "repo_names": r[13] or [],
            "commit_count": r[14] or 0,
        } for r in rows.all()]

    return {"total": total, "results": results}
```

---

### Task 5: 注册路由 + Config

**Files:**
- Modify: `main.py`
- Modify: `config.py`

- [ ] **Step 1: 在 main.py 注册两个新路由**

```python
# 在末尾添加:
from api.crawl_github import router as crawl_github_router
app.include_router(crawl_github_router)

from api.search_github import router as search_github_router
app.include_router(search_github_router)
```

- [ ] **Step 2: 在 config.py 添加 github_token**

```python
    github_token: str = ""
```

---

### Task 6: 测试

**Files:**
- Create: `tests/test_github_client.py`
- Create: `tests/test_crawl_github.py`

- [ ] **Step 1: test_github_client.py — 测试 extract_commit_authors**

```python
import pytest
from services.github_client import extract_commit_authors


def test_extract_commit_authors_basic():
    commits = [
        {"sha": "abc", "commit": {"author": {"name": "Alice", "email": "alice@example.com"}}, "author": {"login": "alice_dev", "id": 1}},
        {"sha": "def", "commit": {"author": {"name": "Bob", "email": "bob@example.com"}}, "author": None},
        {"sha": "ghi", "commit": {"author": {"name": "Alice", "email": "alice@example.com"}}, "author": {"login": "alice_dev", "id": 1}},
    ]
    result = extract_commit_authors(commits)
    assert len(result) == 2
    assert result[0]["email"] == "alice@example.com"
    assert result[0]["github_username"] == "alice_dev"
    assert result[1]["email"] == "bob@example.com"
    assert result[1]["github_username"] is None


def test_extract_commit_authors_skip_empty_email():
    commits = [
        {"sha": "abc", "commit": {"author": {"name": "NoEmail", "email": ""}}, "author": None},
    ]
    assert extract_commit_authors(commits) == []
```

- [ ] **Step 2: test_crawl_github.py — 测试 API 返回 task_id**

```python
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_trigger_github_crawl_returns_task_id():
    resp = client.post("/api/crawl/github", json={
        "query": "reinforcement learning",
        "search_mode": "topic",
        "max_people": 3,
        "max_repos": 1,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "running"
    assert "GitHub crawl started" in data["message"]


def test_trigger_github_crawl_invalid_mode():
    resp = client.post("/api/crawl/github", json={
        "query": "test",
        "search_mode": "invalid",
    })
    assert resp.status_code == 422
```

---

### Task 7: 前端

**Files:**
- Modify: `frontend/lib/types.ts`
- Modify: `frontend/lib/api.ts`
- Create: `frontend/components/GithubCandidateCard.tsx`
- Modify: `frontend/app/page.tsx`

- [ ] **Step 1: types.ts 添加类型**

```typescript
export interface GithubCandidate {
  id: string;
  email: string;
  name: string;
  github_id: number | null;
  github_username: string;
  github_url: string;
  avatar_url: string;
  company: string;
  blog: string;
  location: string;
  bio: string;
  search_query: string;
  search_mode: string;
  repo_names: string[];
  commit_count: number;
}
```

- [ ] **Step 2: api.ts 添加方法**

```typescript
export async function searchGithubCandidates(params: {
  query: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  has_contact?: boolean;
  search_mode?: string | null;
  company?: string | null;
  location?: string | null;
}): Promise<{ total: number; results: GithubCandidate[] }> {
  return apiPost("/api/github/search", params);
}
```

- [ ] **Step 3: GithubCandidateCard.tsx**

```tsx
'use client';

interface GithubCandidateCardProps {
  candidate: {
    id: string;
    email: string;
    name: string;
    github_username: string;
    github_url: string;
    avatar_url: string;
    company: string;
    blog: string;
    location: string;
    bio: string;
    repo_names: string[];
    commit_count: number;
  };
}

export default function GithubCandidateCard({ candidate }: GithubCandidateCardProps) {
  return (
    <div className="bg-white rounded-lg shadow p-4 mb-4 hover:shadow-md transition">
      <div className="flex items-start gap-3">
        {candidate.avatar_url && (
          <img src={candidate.avatar_url} alt="" className="w-12 h-12 rounded-full" />
        )}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-lg truncate">{candidate.name || candidate.github_username}</h3>
            {candidate.company && (
              <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded">{candidate.company}</span>
            )}
          </div>

          {candidate.email && (
            <p className="text-sm text-gray-600">✉️ {candidate.email}</p>
          )}
          {candidate.github_url && (
            <p className="text-sm text-gray-500">
              🐙 <a href={candidate.github_url} target="_blank" className="underline">{candidate.github_username}</a>
            </p>
          )}
          {candidate.blog && (
            <p className="text-sm text-gray-500">🌐 {candidate.blog}</p>
          )}
          {candidate.location && (
            <p className="text-sm text-gray-500">📍 {candidate.location}</p>
          )}
          {candidate.bio && (
            <p className="text-sm text-gray-500 mt-1 line-clamp-2">{candidate.bio}</p>
          )}

          <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
            <span>📦 {candidate.repo_names.length} repos</span>
            <span>📊 {candidate.commit_count} commits</span>
          </div>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: page.tsx 添加 Tab**

参照已有页面结构，在搜索框下方增加三个 Tab 按钮：

```tsx
const [activeTab, setActiveTab] = useState<'papers' | 'github'>('papers');
const [githubResults, setGithubResults] = useState<GithubCandidate[]>([]);

// Tab 切换
<div className="flex gap-4 mb-4">
  <button onClick={() => setActiveTab('papers')} className={activeTab === 'papers' ? 'font-bold underline' : ''}>学术论文</button>
  <button onClick={() => setActiveTab('github')} className={activeTab === 'github' ? 'font-bold underline' : ''}>GitHub</button>
</div>

// GitHub 搜索
{activeTab === 'github' && githubResults.map(c => <GithubCandidateCard key={c.id} candidate={c} />)}
```
