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
