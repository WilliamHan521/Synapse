# Author-Papers 展示增强 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在作者搜索和详情接口中展示全部论文（原先只展示引用最高的 3 篇），按年份降序排列。

**Architecture:** 去除 4 个位置的 `.limit(3)` 并将排序从 `citation_count DESC` 改为 `year DESC`。涉及文件：`services/search_service.py`、`api/search.py`、`api/candidates.py`。

**Tech Stack:** Python, SQLAlchemy, FastAPI, PostgreSQL

---

### Task 1: 修改 `services/search_service.py` 的 `_enrich_papers()`

**文件:**
- Modify: `services/search_service.py:31-47`

- [ ] **Step 1: 修改 `_enrich_papers()` 的 SQL 查询**

  将:
  ```python
  async def _enrich_papers(session: AsyncSession, results: list[dict]):
      for r in results:
          rows = await session.execute(
              text("""
                  SELECT p.title, p.year, p.venue, p.url
                  FROM papers p
                  JOIN author_papers ap ON p.id = ap.paper_id
                  WHERE ap.author_id = :aid
                  ORDER BY p.citation_count DESC
                  LIMIT 3
              """),
              {"aid": r["id"]},
          )
          r["recent_papers"] = [
              {"title": row.title, "year": row.year, "venue": row.venue, "url": row.url or ""}
              for row in rows.all()
          ]
  ```

  改为:
  ```python
  async def _enrich_papers(session: AsyncSession, results: list[dict]):
      for r in results:
          rows = await session.execute(
              text("""
                  SELECT p.title, p.year, p.venue, p.url
                  FROM papers p
                  JOIN author_papers ap ON p.id = ap.paper_id
                  WHERE ap.author_id = :aid
                  ORDER BY p.year DESC
              """),
              {"aid": r["id"]},
          )
          r["recent_papers"] = [
              {"title": row.title, "year": row.year, "venue": row.venue, "url": row.url or ""}
              for row in rows.all()
          ]
  ```

- [ ] **Step 2: 运行现有测试确认仍然通过**

  Run: `cd talentmap/backend && ./venv/bin/python -m pytest tests/test_search_service.py -v`
  Expected: 3 passed (test_fulltext_search_returns_results, test_vector_search_returns_results, test_fulltext_search_empty_result_returns_empty_list)

- [ ] **Step 3: Commit**

  ```bash
  git add talentmap/backend/services/search_service.py
  git commit -m "feat: 搜索服务返回作者全部论文，按年份降序"
  ```

---

### Task 2: 修改 `api/search.py` 的 `_enrich_author()` 和 `_search_by_category()`

**文件:**
- Modify: `api/search.py:66-78`
- Modify: `api/search.py:118-130`

- [ ] **Step 1: 修改 `_enrich_author()` 去掉 LIMIT 3 并改按 year 排序**

  将:
  ```python
  async def _enrich_author(session, author) -> dict:
      papers_sql = (
          select(PaperModel)
          .join(AuthorPaper)
          .where(AuthorPaper.author_id == author.id)
          .order_by(PaperModel.citation_count.desc())
          .limit(3)
      )
  ```

  改为:
  ```python
  async def _enrich_author(session, author) -> dict:
      papers_sql = (
          select(PaperModel)
          .join(AuthorPaper)
          .where(AuthorPaper.author_id == author.id)
          .order_by(PaperModel.year.desc())
      )
  ```

- [ ] **Step 2: 修改 `_search_by_category()` 去掉 LIMIT 3 并改按 year 排序**

  将:
  ```python
          papers_sql = (
              select(PaperModel)
              .join(AuthorPaper)
              .where(AuthorPaper.author_id == row.id)
              .order_by(PaperModel.citation_count.desc())
              .limit(3)
          )
  ```

  改为:
  ```python
          papers_sql = (
              select(PaperModel)
              .join(AuthorPaper)
              .where(AuthorPaper.author_id == row.id)
              .order_by(PaperModel.year.desc())
          )
  ```

- [ ] **Step 3: 运行现有 API 搜索测试**

  Run: `cd talentmap/backend && ./venv/bin/python -m pytest tests/test_api_search.py -v`
  Expected: 全部 passed

- [ ] **Step 4: Commit**

  ```bash
  git add talentmap/backend/api/search.py
  git commit -m "feat: 搜索API返回作者全部论文，按年份降序"
  ```

---

### Task 3: 修改 `api/candidates.py` 的 `get_candidate()`

**文件:**
- Modify: `api/candidates.py:18-29`

- [ ] **Step 1: 修改 `get_candidate()` 去掉 LIMIT 3 并改按 year 排序**

  将:
  ```python
          papers_sql = (
              select(Paper)
              .join(AuthorPaper)
              .where(AuthorPaper.author_id == candidate_id)
              .order_by(Paper.citation_count.desc())
              .limit(3)
          )
          papers_result = await session.execute(papers_sql)
          recent_papers = [
              {"title": p.title, "year": p.year, "venue": p.venue}
              for (p,) in papers_result.all()
          ]
  ```

  改为:
  ```python
          papers_sql = (
              select(Paper)
              .join(AuthorPaper)
              .where(AuthorPaper.author_id == candidate_id)
              .order_by(Paper.year.desc())
          )
          papers_result = await session.execute(papers_sql)
          recent_papers = [
              {"title": p.title, "year": p.year, "venue": p.venue}
              for (p,) in papers_result.all()
          ]
  ```

- [ ] **Step 2: 运行现有候选人 API 测试**

  Run: `cd talentmap/backend && ./venv/bin/python -m pytest tests/test_api_candidates.py -v`
  Expected: 全部 passed

- [ ] **Step 3: Commit**

  ```bash
  git add talentmap/backend/api/candidates.py
  git commit -m "feat: 候选人详情返回全部论文，按年份降序"
  ```

---

### Task 4: 更新搜索服务测试验证新行为

**文件:**
- Modify: `tests/test_search_service.py`

- [ ] **Step 1: 添加测试验证 `_enrich_papers()` 返回论文且包含年份/venue**

  在 `test_search_service.py` 末尾添加:

  ```python
  @pytest.mark.asyncio
  async def test_fulltext_search_papers_include_year_and_venue():
      mock_session = AsyncMock()
      mock_execute = MagicMock()
      mock_execute.all.side_effect = [
          [MagicMock(id="uuid1", name="Jane Doe", affiliation="Stanford",
                     topics=["RLHF"], paper_count=10, citation_count=100,
                     h_index=5.0, email="jane@stanford.edu", email_status="available")],
          [MagicMock(title="Paper 2025", year=2025, venue="NeurIPS", url="http://x.com"),
           MagicMock(title="Paper 2023", year=2023, venue="ICML", url="")],
      ]
      mock_session.execute.return_value = mock_execute
      from services.search_service import fulltext_search
      results = await fulltext_search(mock_session, "RLHF", limit=20)
      assert len(results) == 1
      assert len(results[0]["recent_papers"]) == 2
      assert results[0]["recent_papers"][0]["year"] == 2025
      assert results[0]["recent_papers"][0]["venue"] == "NeurIPS"
  ```

- [ ] **Step 2: 运行测试确认通过**

  Run: `cd talentmap/backend && ./venv/bin/python -m pytest tests/test_search_service.py -v`
  Expected: 4 passed（原有 3 个 + 新增 1 个）

- [ ] **Step 3: Commit**

  ```bash
  git add talentmap/backend/tests/test_search_service.py
  git commit -m "test: 添加作者论文按年份降序返回的测试"
  ```

---

### 自检清单

- [ ] Spec 覆盖：`docs/specs/2026-05-27-author-papers-enhancement-design.md` 中的每个决策点都有对应任务
- [ ] 无占位符：所有步骤包含完整代码和命令
- [ ] 类型一致：所有修改保持现有函数签名不变
