# GitHub 候选人 LLM 验证 — 设计文档

> **版本:** v1.0
> **最后更新:** 2026-05-29
> **状态:** 待实现

**Goal:** 对 GitHub 爬取入库的候选人，通过 LLM 自动验证其是否真正属于目标子类别，并生成简要评价。

**Architecture:** 新增 `services/github_verifier.py` 服务层，复用现有的 `llm_service.generate_text()` 做 LLM 调用。提供纯文本模式（默认）和可扩展的网页浏览模式。默认使用 opencode 免费模型，`.env` 改 `llm_provider=openai` 即可切换到付费 API。

**Tech Stack:** Python, FastAPI, opencode deepseek-v4-flash-free / OpenAI-compatible API

---

## 1. 数据模型

`github_authors` 表新增两个字段（`db_init.py` 中加 ALTER TABLE + COMMENT）：

```sql
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_verified BOOLEAN DEFAULT NULL;
ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_evaluation TEXT;
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `llm_verified` | `BOOLEAN DEFAULT NULL` | `true`=验证通过, `false`=不匹配, `null`=待验证 |
| `llm_evaluation` | `TEXT` | LLM 评价摘要（如"Intel 资深工程师，熟悉 DeepSpeed ZeRO"） |

## 2. 提示词管理

**文件:** `prompts/github_verify_prompt.txt`

跟 `prompts/outreach_prompt.txt` 并列，启动时自动读取到内存。

```
你是一位 AI 领域技术人才评估专家。请根据候选人信息和目标方向，...
```

用户可自由编辑此文件调整评估规则，重启服务后生效。

## 3. 新增服务 — `services/github_verifier.py`

### 核心函数

```python
async def verify_candidate(candidate: dict, sub_category: str, browser: bool = False) -> dict:
    """对单个 GitHub 候选人做 LLM 验证。
    
    Args:
        candidate: github_authors 行数据（name, company, bio, location, repos, github_username, blog 等）
        sub_category: 目标子类别名称
        browser: 是否启用网页抓取补充（默认 False）
    
    Returns:
        {"verified": True/False, "evaluation": "..."}
    """
```

### 文本构建逻辑

```python
def _build_prompt(candidate: dict, sub_category: str) -> str:
    lines = [
        f"目标方向：{sub_category}",
        f"候选人：{candidate.get('name', '')}",
        f"GitHub：{candidate.get('github_username', '')}",
        f"公司：{candidate.get('company', '')}",
        f"个人网站：{candidate.get('blog', '')}",
        f"地点：{candidate.get('location', '')}",
        f"简介：{candidate.get('bio', '')}",
        "贡献仓库：",
    ]
    repos = candidate.get("repos", {})
    if isinstance(repos, dict):
        for name, info in repos.items():
            desc = (info.get("description", "") or "")[:100]
            stars = info.get("stars", 0)
            lines.append(f"  - {name} ★{stars} {desc}")
    return "\n".join(lines)
```

### 文本模式 vs 网页浏览模式

```python
async def verify_candidate(candidate, sub_category, browser=False):
    prompt = _build_prompt(candidate, sub_category)

    if browser:
        web_info = await _fetch_web_enrichment(candidate)
        if web_info:
            prompt += "\n\n### 网页补充信息\n" + web_info

    raw = await generate_text(GITHUB_VERIFY_SYSTEM_PROMPT, prompt)
    return _parse_response(raw)
```

`_fetch_web_enrichment` 预留接口：

```python
async def _fetch_web_enrichment(candidate: dict) -> str:
    """抓取 blog 和 GitHub profile README 补充信息。当前返回空，后续实现。"""
    return ""
```

### LLM 调用链路

```
verify_candidate()
  → generate_text(system_prompt, user_prompt)    # llm_service.py
    → llm_provider == "opencode"
      → _generate_via_opencode()                  # 调用 opencode 免费模型
    → llm_provider == "openai"
      → _generate_via_openai()                    # 调用 OpenAI API
```

### 响应解析

```python
import re, json

def _parse_response(raw: str) -> dict:
    """从 LLM 响应中提取 JSON。"""
    m = re.search(r'\{[^{}]*"verified"[^{}]*\}', raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    return {"verified": None, "evaluation": "解析失败"}
```

## 4. 新增 API

### 批量触发验证

```
POST /api/github/verify

Request:
{
    "sub_category": "分布式训练框架与并行策略",
    "candidate_ids": []       # 空 = 所有 llm_verified IS NULL 的
}

Response:
{
    "status": "running",
    "message": "开始验证 5 位候选人"
}
```

后台任务逻辑：

```python
async def _process_verify_batch(sub_category: str, candidate_ids: list[str] | None):
    async with async_session() as session:
        if candidate_ids:
            rows = await session.execute(
                text("SELECT * FROM github_authors WHERE id = ANY(:ids)"),
                {"ids": candidate_ids},
            )
        else:
            rows = await session.execute(
                text("SELECT * FROM github_authors WHERE llm_verified IS NULL"),
            )
        for row in rows:
            candidate = dict(row._mapping)
            result = await verify_candidate(candidate, sub_category)
            await session.execute(
                text("UPDATE github_authors SET llm_verified = :v, llm_evaluation = :e WHERE id = :id"),
                {"v": result.get("verified"), "e": result.get("evaluation"), "id": candidate["id"]},
            )
        await session.commit()
```

### 自动验证（爬取时触发）

`GithubCrawlRequest` 新增参数：

```python
auto_verify: bool = Field(default=False, description="爬取完成后自动 LLM 验证")
```

当 `auto_verify=True` 时，爬取任务最后触发 `_process_verify_batch(sub_category, None)`。

## 5. Provider 切换

不改代码，改 `.env`：

```bash
# 使用 opencode 免费模型（默认）
llm_provider=opencode
opencode_url=http://localhost:3000
opencode_model=opencode/deepseek-v4-flash-free

# 切换到付费 API
llm_provider=openai
openai_api_key=sk-xxx
openai_base_url=https://api.openai.com/v1
llm_model=gpt-4o-mini
```

## 6. 前端改动

### `GithubCandidate` 类型新增

```typescript
llm_verified: boolean | null;
llm_evaluation: string;
```

### 卡片展示

在 `GithubCandidateCard.tsx` 公司/邮箱下方增加 AI 验证区块：

```tsx
{candidate.llm_verified !== null && (
  candidate.llm_verified
    ? <div className="rounded bg-green-50 border border-green-200 px-2.5 py-1.5 text-xs mt-2">
        <span className="text-green-700 font-medium">✅ AI 验证通过</span>
        {candidate.llm_evaluation && (
          <p className="text-green-600 mt-0.5">{candidate.llm_evaluation}</p>
        )}
      </div>
    : <div className="rounded bg-yellow-50 border border-yellow-200 px-2.5 py-1.5 text-xs mt-2">
        <span className="text-yellow-700 font-medium">⏳ 待验证</span>
      </div>
)}
{candidate.llm_verified === null && (
  <div className="rounded bg-gray-50 border border-gray-200 px-2.5 py-1.5 text-xs mt-2">
    <span className="text-gray-500">⏳ AI 验证未执行</span>
  </div>
)}
```

### 搜索 API 输出

`/api/github/search` 搜索结果增加两个字段：

```json
{
  "llm_verified": true,
  "llm_evaluation": "Intel 资深工程师，熟悉 DeepSpeed ZeRO 和混合并行策略"
}
```

## 7. 文件清单

| 文件 | 操作 | 说明 |
|------|------|------|
| `services/github_verifier.py` | 新建 | LLM 验证服务 |
| `prompts/github_verify_prompt.txt` | 新建 | 验证提示词模板 |
| `api/crawl_github.py` | 修改 | 增加 `auto_verify` 参数 |
| `api/verify_github.py` | 新建 | `POST /api/github/verify` 端点 |
| `models/database.py` | 修改 | `GithubAuthor` 加 `llm_verified`, `llm_evaluation` |
| `db_init.py` | 修改 | ALTER TABLE + COMMENT |
| `api/search_github.py` | 修改 | 返回 `llm_verified`, `llm_evaluation` |
| `frontend/lib/types.ts` | 修改 | `GithubCandidate` 加两个字段 |
| `frontend/components/GithubCandidateCard.tsx` | 修改 | 显示 AI 验证结果区块 |

## 8. 实现任务

### Task 1: DB + 模型层
- `models/database.py`: `GithubAuthor` 加 `llm_verified = Column(Boolean, default=None, nullable=True)` 和 `llm_evaluation = Column(Text, nullable=True)`
- `db_init.py`: ALTER TABLE + COMMENT

### Task 2: 提示词文件
- `prompts/github_verify_prompt.txt`: 写入提示词模板

### Task 3: `services/github_verifier.py`
- `_build_prompt()`: 构造 prompt
- `_parse_response()`: 解析 JSON
- `verify_candidate()`: 核心函数
- `_fetch_web_enrichment()`: 预留空实现

### Task 4: `api/verify_github.py`
- `VerifyRequest`: sub_category + candidate_ids
- `POST /api/github/verify`: 触发后台批量验证
- `_process_verify_batch()`: 后台任务

### Task 5: 爬取集成
- `api/crawl_github.py`: `GithubCrawlRequest` 加 `auto_verify`
- 爬取完成后 if auto_verify: 触发验证

### Task 6: 搜索 API
- `api/search_github.py`: SELECT + 返回 `llm_verified`, `llm_evaluation`

### Task 7: 前端
- `types.ts`: 加两个字段
- `GithubCandidateCard.tsx`: 加 AI 验证结果展示
