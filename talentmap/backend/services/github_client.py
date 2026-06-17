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
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
        resp = await client.get(url, params=params, headers=_headers())
    if resp.status_code == 422:
        logger.info(f"GitHub Search API 达到页数上限 (page={page})")
        return []
    resp.raise_for_status()
    data = resp.json()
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
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
        resp = await client.get(url, params=params, headers=_headers())
    if resp.status_code == 409:
        logger.warning(f"Empty repo {owner}/{repo}, skipping")
        return []
    resp.raise_for_status()
    return resp.json()


async def get_repo_total_commits(owner: str, repo: str) -> int:
    """获取仓库的真实总 commit 数（通过 Link header 解析）"""
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits"
    params = {"per_page": 1, "anon": "true"}
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
        resp = await client.get(url, params=params, headers=_headers())
    if resp.status_code == 409:
        return 0
    resp.raise_for_status()
    import re
    m = re.search(r'page=(\d+)>; rel="last"', resp.headers.get("link", ""))
    return int(m.group(1)) if m else 0


async def get_user_profile(username: str) -> Optional[dict]:
    url = f"{GITHUB_API_BASE}/users/{username}"
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
        resp = await client.get(url, headers=_headers())
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def get_user_repos(username: str, max_repos: int = 5) -> list[dict]:
    """获取用户个人拥有的仓库（按 stars 排序，取前 max_repos 个）"""
    url = f"{GITHUB_API_BASE}/users/{username}/repos"
    params = {"sort": "stars", "per_page": max_repos, "type": "owner"}
    async with httpx.AsyncClient(timeout=30, proxy=None) as client:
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


def extract_commit_authors(commits: list[dict]) -> list[dict]:
    seen = set()
    results = []
    for c in commits:
        ca = c.get("commit", {}).get("author", {})
        email = (ca.get("email") or "").strip().lower()
        name = (ca.get("name") or "").strip()
        if not email or email in seen:
            continue
        if email.endswith("@users.noreply.github.com"):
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
