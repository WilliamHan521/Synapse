import uuid
import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import text
from models.base import async_session
from services.github_client import search_repos, get_repo_commits, get_repo_total_commits, get_user_profile, get_user_repos, extract_commit_authors
from services.author_filter import is_chinese_name
from services.company_mapper import infer_company
from services.backfill_service import normalize_cjk_latin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/crawl/github", tags=["github_crawl"])


class GithubCrawlRequest(BaseModel):
    query: str = Field(..., min_length=2)
    search_mode: str = Field(default="topic", pattern="^(name|topic)$")
    max_people: int = Field(default=10, ge=1, le=500)
    max_repos: int = Field(default=50, ge=1, le=1000)
    max_commits: int = Field(default=100, ge=1, le=500)
    min_stars: int = Field(default=50, ge=0)
    commit_since: Optional[str] = None
    skip_searched: bool = True
    filter_chinese: bool = False
    sub_category: Optional[str] = None
    auto_verify: bool = Field(default=False)
    sync: bool = Field(default=True)


@router.post("")
async def trigger_github_crawl(req: GithubCrawlRequest, background_tasks: BackgroundTasks):
    if req.sync:
        results, people_found, dedup_count, repo_logs, repos_checked, repos_skipped = await _process_github_crawl(
            req.query, req.search_mode, req.max_people, req.max_repos,
            req.max_commits, req.min_stars, req.commit_since,
            req.skip_searched, req.filter_chinese, req.sub_category,
            auto_verify=req.auto_verify, sync_mode=True,
        )
        return {
            "status": "completed",
            "people_found": people_found,
            "dedup_count": dedup_count,
            "repos_checked": repos_checked,
            "repos_skipped": repos_skipped,
            "repo_logs": repo_logs,
            "results": results,
        }
    else:
        background_tasks.add_task(
            _process_github_crawl,
            req.query, req.search_mode, req.max_people, req.max_repos,
            req.max_commits, req.min_stars, req.commit_since,
            req.skip_searched, req.filter_chinese, req.sub_category,
            auto_verify=req.auto_verify,
        )
        return {
            "status": "running",
            "message": f"github crawl started for query '{req.query}' via {req.search_mode} mode",
        }


def _parse_commit_date(commit_dict: dict) -> Optional[datetime]:
    author = commit_dict.get("commit", {}).get("author", {})
    date_str = author.get("date")
    if date_str:
        try:
            return datetime.fromisoformat(date_str.rstrip("Z")).replace(tzinfo=timezone.utc)
        except Exception:
            pass
    return None


def _parse_dt(s):
    if not s:
        return None
    return datetime.fromisoformat(s.rstrip("Z")).replace(tzinfo=timezone.utc)


def _build_github_summary(name, company, bio, location, repos, commit_count, llm_match_reason, sub_category="", llm_evaluation="", skill_tags=None):
    parts = [f"Name: {name or ''}."]
    if sub_category:
        parts.append(f" Category: {sub_category}.")
    if company:
        parts.append(f" Company: {company}.")
    if bio:
        parts.append(f" Bio: {bio}.")
    if location:
        parts.append(f" Location: {location}.")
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
    if llm_match_reason:
        parts.append(f" AI match: {llm_match_reason}.")
    if llm_evaluation:
        parts.append(f" Evaluation: {llm_evaluation}.")
    if skill_tags:
        all_tags = skill_tags.get("cn", []) + skill_tags.get("en", [])
        if all_tags:
            parts.append(f" Tags: {', '.join(all_tags)}.")
    return normalize_cjk_latin("".join(parts))


async def _fetch_commits_paged(owner: str, name: str, since: Optional[str], until: Optional[str], max_count: int):
    all_c = []
    for p in range(1, 100):
        try:
            batch = await get_repo_commits(owner, name, per_page=100, page=p, since=since, until=until)
        except Exception as e:
            logger.warning(f"Commits fetch failed for {owner}/{name}: {e}")
            break
        if not batch:
            break
        all_c.extend(batch)
        if len(batch) < 100 or len(all_c) >= max_count:
            break
    return all_c


async def _process_github_crawl(
    query: str,
    search_mode: str,
    max_people: int,
    max_repos: int,
    max_commits: int,
    min_stars: int,
    commit_since: Optional[str],
    skip_searched: bool = True,
    filter_chinese: bool = False,
    sub_category: Optional[str] = None,
    auto_verify: bool = False,
    sync_mode: bool = False,
):
    page = 1
    people_found = 0
    dedup_count = 0
    repos_checked = 0
    repos_skipped = 0
    results = []
    repo_logs = []

    while people_found < max_people and repos_checked < max_repos:
        repos = await search_repos(query, page=page)
        if not repos:
            break

        for repo in repos:
            if repo["stars"] < min_stars:
                continue
            if repos_checked >= max_repos:
                break

            repo_people_before = people_found

            async with async_session() as session:
                state_row = await session.execute(
                    text("SELECT newest_sha, newest_date, oldest_date, processed_count FROM github_repo_state WHERE repo_full_name = :r"),
                    {"r": repo["full_name"]},
                )
                state = state_row.fetchone()

                repo_info = {
                    repo["full_name"]: {
                        "description": repo.get("description") or "",
                        "stars": repo["stars"],
                        "html_url": repo["html_url"],
                        "language": repo.get("language"),
                        "topics": repo.get("topics", []),
                    }
                }

                # 写入 github_repos（仓库主表）
                try:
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
                except Exception:
                    pass

                phase1_commits = []
                phase2_commits = []

                # ═══════════════════════════════════════
                # Phase 1: 检查并爬取新 commit（往前）
                # ═══════════════════════════════════════
                if state and state.newest_date:
                    try:
                        latest = await get_repo_commits(repo["owner"], repo["name"], per_page=1, page=1)
                    except Exception:
                        latest = None
                    has_new = (
                        latest
                        and len(latest) > 0
                        and latest[0].get("sha") != state.newest_sha
                    )
                    if has_new:
                        since_str = state.newest_date.isoformat()
                        phase1_commits = await _fetch_commits_paged(
                            repo["owner"], repo["name"],
                            since=since_str, until=None,
                            max_count=max_commits,
                        )

                # ═══════════════════════════════════════
                # 首次爬取（无状态）
                # ═══════════════════════════════════════
                if not state:
                    phase1_commits = await _fetch_commits_paged(
                        repo["owner"], repo["name"],
                        since=commit_since, until=None,
                        max_count=max_commits,
                    )

                # ═══════════════════════════════════════
                # Phase 2: 继续爬更老的 commit（往后）
                # ═══════════════════════════════════════
                still_need = people_found - repo_people_before < max_people
                can_go_older = state and state.oldest_date and commit_since and state.oldest_date > (
                    datetime.fromisoformat(commit_since).replace(tzinfo=timezone.utc)
                    if "T" in commit_since
                    else datetime.strptime(commit_since, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                )
                if still_need and can_go_older:
                    until_str = state.oldest_date.isoformat()
                    phase2_commits = await _fetch_commits_paged(
                        repo["owner"], repo["name"],
                        since=commit_since, until=until_str,
                        max_count=max_commits,
                    )

                all_commits = phase1_commits + phase2_commits

                if not all_commits:
                    if state and state.oldest_date and commit_since:
                        repo_logs.append({
                            "repo": repo["full_name"],
                            "stars": repo["stars"],
                            "description": (repo.get("description") or "")[:120],
                            "commits_checked": 0,
                            "total_commits": state.processed_count if state else 0,
                            "people_found": 0,
                            "skipped": True,
                            "skip_reason": "已覆盖到起始日期",
                        })
                        repos_skipped += 1
                    else:
                        repo_logs.append({
                            "repo": repo["full_name"],
                            "stars": repo["stars"],
                            "description": (repo.get("description") or "")[:120],
                            "commits_checked": 0,
                            "total_commits": 0,
                            "people_found": 0,
                            "skipped": True,
                            "skip_reason": "无可遍历 commit",
                        })
                        repos_checked += 1
                    continue

                # ── 提取作者 & 过滤 ──
                authors = extract_commit_authors(all_commits[:max_commits])

                for entry in authors:
                    if filter_chinese and not is_chinese_name(entry.get("name", "")):
                        continue
                    email = entry.get("email", "").strip().lower()
                    if not email:
                        continue

                    existing = await session.execute(
                        text("SELECT id, repos FROM github_authors WHERE email = :e"),
                        {"e": email},
                    )
                    row = existing.fetchone()
                    if row:
                        current_repos = dict(row[1] or {}) if row[1] else {}
                        if repo_info:
                            current_repos.update(repo_info)
                        await session.execute(text("""
                            UPDATE github_authors SET
                                name = COALESCE(NULLIF(:n, ''), name),
                                github_username = COALESCE(:gu, github_username),
                                github_id = COALESCE(:gi, github_id),
                                avatar_url = COALESCE(:av, avatar_url),
                                company = COALESCE(:co, company),
                                blog = COALESCE(:bl, blog),
                                location = COALESCE(:loc, location),
                                bio = COALESCE(:bi, bio),
                                repo_names = CASE WHEN NOT (:rn = ANY(repo_names)) THEN array_append(repo_names, :rn) ELSE repo_names END,
                                repos = :rps,
                                commit_count = commit_count + 1,
                                sub_category = COALESCE(:sc, sub_category),
                                inferred_company = COALESCE(:ic, inferred_company),
                                last_updated = NOW()
                            WHERE id = :id
                        """), {"n": entry.get("name", ""), "gu": entry.get("github_username"),
                               "gi": entry.get("github_id"), "av": entry.get("avatar_url"),
                               "co": None, "bl": None, "loc": None, "bi": None,
                               "rn": repo["full_name"], "rps": json.dumps(current_repos, ensure_ascii=False),
                               "sc": sub_category, "ic": infer_company(email), "id": row[0]})
                        try:
                            await session.execute(text("""
                                INSERT INTO github_author_repos (author_id, repo_full_name, is_own, commit_count, recent_commits, first_commit_at, last_commit_at)
                                VALUES (:aid, :rn, FALSE, :cc, :rc, NOW(), NOW())
                                ON CONFLICT (author_id, repo_full_name) DO UPDATE
                                SET commit_count = github_author_repos.commit_count + 1,
                                    recent_commits = :rc,
                                    last_commit_at = NOW()
                            """), {
                                "aid": str(row[0]), "rn": repo["full_name"],
                                "cc": 1, "rc": [c.get("commit", {}).get("message", "")[:200] for c in all_commits[:3] if c.get("commit")],
                            })
                        except Exception:
                            pass
                        dedup_count += 1
                        continue

                    author_id = uuid.uuid4()
                    gh_username = entry.get("github_username")
                    github_url = f"https://github.com/{gh_username}" if gh_username else None

                    await session.execute(text("""
                        INSERT INTO github_authors (id, email, name, github_id, github_username, github_url,
                            avatar_url, company, blog, location, bio, search_query, search_mode, sub_category, repo_names, repos, commit_count, inferred_company)
                        VALUES (:id, :email, :name, :gi, :gu, :gurl, :av, :co, :bl, :loc, :bi, :sq, :sm, :sc, ARRAY[:rn], :rps, 1, :ic)
                    """), {"id": author_id, "email": email, "name": entry.get("name", ""),
                           "gi": entry.get("github_id"), "gu": gh_username, "gurl": github_url,
                           "av": entry.get("avatar_url"), "co": None, "bl": None, "loc": None, "bi": None,
                           "sq": query, "sm": search_mode, "sc": sub_category,
                           "rn": repo["full_name"], "rps": json.dumps(repo_info, ensure_ascii=False),
                            "ic": infer_company(email)})

                    # 写入关联表
                    try:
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
                    except Exception:
                        pass

                    profile = None
                    if gh_username:
                        try:
                            profile = await get_user_profile(gh_username)
                            if profile:
                                await session.execute(text("""
                                    UPDATE github_authors SET company = :co, blog = :bl,
                                        location = :loc, bio = :bi, raw_data = :rd,
                                        followers = :fol, public_repos = :pr,
                                        hireable = :hir, account_created_at = :aca,
                                        twitter_username = :tw
                                    WHERE id = :id
                                """), {"co": profile.get("company"), "bl": profile.get("blog"),
                                       "loc": profile.get("location"), "bi": profile.get("bio"),
                                       "rd": profile, "id": author_id,
                                       "fol": profile.get("followers", 0),
                                       "pr": profile.get("public_repos", 0),
                                       "hir": profile.get("hireable"),
                                       "aca": _parse_dt(profile.get("created_at")),
                                       "tw": profile.get("twitter_username")})
                        except Exception:
                            pass

                    people_found += 1
                    logger.info(f"  NEW: {entry.get('name', '')} <{email}> repo: {repo['full_name']}")

                    if sync_mode:
                        company = (profile.get("company") if profile else None) or ""
                        bio = (profile.get("bio") if profile else None) or ""
                        loc = (profile.get("location") if profile else None) or ""
                        blog = (profile.get("blog") if profile else None) or ""

                        # 爬取个人仓库
                        personal_repos_list = []
                        if gh_username:
                            try:
                                personal_repos_list = await get_user_repos(gh_username, max_repos=5)
                                for pr in personal_repos_list:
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

                        summary = _build_github_summary(entry.get("name", ""), company, bio, loc, repo_info, 1, None, sub_category or "", "")[:8000]
                        ce_id = str(uuid.uuid4())
                        await session.execute(text(f"""
                            INSERT INTO candidate_embeddings (id, source_type, source_id, email, name, summary_text, embedding)
                            VALUES ('{ce_id}', 'github', :sid, :email, :name, :summary, NULL)
                            ON CONFLICT (source_type, source_id) DO UPDATE
                            SET email = EXCLUDED.email, name = EXCLUDED.name,
                                summary_text = EXCLUDED.summary_text, updated_at = NOW()
                        """), {"sid": str(author_id), "email": email, "name": entry.get("name", ""), "summary": summary})
                        results.append({
                            "id": str(author_id), "email": email, "name": entry.get("name", ""),
                            "github_id": entry.get("github_id"), "github_username": gh_username or "",
                            "github_url": github_url or "", "avatar_url": entry.get("avatar_url") or "",
                            "company": company, "blog": blog, "location": loc, "bio": bio,
                            "search_query": query, "search_mode": search_mode,
                            "repo_names": [repo["full_name"]], "repos": repo_info, "commit_count": 1,
                            "llm_verified": None, "llm_evaluation": "", "llm_match_reason": "",
                            "sub_category": sub_category or "", "verified_at": None,
                            "inferred_company": infer_company(email) or "",
                        })

                    if people_found >= max_people:
                        break

                # ── 更新仓库状态 ──
                newest_date_val = None
                oldest_date_val = None
                if phase1_commits:
                    newest_date_val = _parse_commit_date(phase1_commits[0])
                if phase2_commits:
                    oldest_date_val = _parse_commit_date(phase2_commits[-1])
                elif phase1_commits and not state:
                    oldest_date_val = _parse_commit_date(phase1_commits[-1])

                batch_newest_sha = phase1_commits[0].get("sha", "") if phase1_commits else ""
                batch_oldest_sha = all_commits[-1].get("sha", "") if all_commits else ""

                await session.execute(text("""
                    INSERT INTO github_repo_state (repo_full_name, newest_sha, newest_date, oldest_sha, oldest_date, processed_count, last_checked)
                    VALUES (:r, :ns, :nd, :os, :od, :cnt, NOW())
                    ON CONFLICT (repo_full_name) DO UPDATE SET
                        newest_sha = CASE WHEN :ns IS NOT NULL AND :ns != '' THEN :ns ELSE github_repo_state.newest_sha END,
                        newest_date = CASE WHEN :nd IS NOT NULL THEN :nd ELSE github_repo_state.newest_date END,
                        oldest_sha = CASE WHEN :os IS NOT NULL AND :os != '' THEN :os ELSE github_repo_state.oldest_sha END,
                        oldest_date = CASE
                            WHEN :od IS NOT NULL AND (github_repo_state.oldest_date IS NULL OR :od < github_repo_state.oldest_date)
                            THEN :od ELSE github_repo_state.oldest_date END,
                        processed_count = github_repo_state.processed_count + :cnt,
                        last_checked = NOW()
                """), {
                    "r": repo["full_name"],
                    "ns": batch_newest_sha,
                    "nd": newest_date_val,
                    "os": batch_oldest_sha,
                    "od": oldest_date_val,
                    "cnt": len(all_commits),
                })
                await session.commit()

            this_repo_people = people_found - repo_people_before
            total_commits = (state.processed_count if state else 0) + len(all_commits)
            repo_total = await get_repo_total_commits(repo["owner"], repo["name"])
            repo_logs.append({
                "repo": repo["full_name"],
                "stars": repo["stars"],
                "description": (repo.get("description") or "")[:120],
                "commits_checked": len(all_commits[:max_commits]),
                "total_commits": total_commits,
                "repo_total_commits": repo_total,
                "people_found": this_repo_people,
                "skipped": False,
                "skip_reason": None,
            })
            repos_checked += 1
            logger.info(f"  Repo {repo['full_name']}: {people_found}/{max_people} people found, {dedup_count} deduped")
            if people_found >= max_people:
                break

        if repos_checked >= max_repos:
            break
        page += 1
        await asyncio.sleep(0.5)

    logger.info(f"github crawl finished: {people_found} new, {dedup_count} deduped from {repos_checked} repos ({repos_skipped} skipped)")

    if sync_mode and auto_verify and sub_category:
        logger.info(f"Auto-verify triggered for {sub_category}")
        from services.github_verifier import verify_candidate
        async with async_session() as session:
            rows = await session.execute(
                text("SELECT * FROM github_authors WHERE sub_category = :sc AND llm_verified IS NULL ORDER BY last_updated ASC NULLS FIRST LIMIT 20"),
                {"sc": sub_category},
            )
            for row in rows.all():
                candidate = dict(row._mapping)
                try:
                    result = await verify_candidate(candidate, target_role=sub_category)
                    await session.execute(
                        text("UPDATE github_authors SET llm_verified = :v, llm_score = :sc, llm_evaluation = :e, llm_match_reason = :mr, verified_at = NOW(), last_updated = NOW() WHERE id = :id"),
                        {"v": result.get("verified"), "sc": result.get("score"), "e": result.get("evaluation"), "mr": result.get("match_reason"), "id": candidate["id"]},
                    )
                    await session.commit()
                except Exception as e:
                    await session.rollback()
                    logger.error(f"Verify failed for {candidate.get('name', '')}: {e}")
        logger.info("Auto-verify complete")

    if sync_mode:
        return results, people_found, dedup_count, repo_logs, repos_checked, repos_skipped
