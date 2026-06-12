# AI 高端人才寻访工具 — 系统架构设计文档

> **版本**: v1.5  
> **状态**: Active  
> **最后更新**: 2026-06-01  

---

## 1. 架构总览

```
┌──────────────────────────────────────────────────────────────────┐
│                    前端层 (Next.js 14)                            │
│  ┌──────────────┐ ┌────────────────┐ ┌──────────┐ ┌───────────┐ │
│  │ 搜索页面      │ │ 候选人列表       │ │ 邮件预览  │ │ 发送记录   │ │
│  │ (论文/GitHub) │ │ (分类+筛选+分页) │ │          │ │           │ │
│  └──────────────┘ └────────────────┘ └──────────┘ └───────────┘ │
└────────────────────────┬─────────────────────────────────────────┘
                         │ REST API
┌────────────────────────┴─────────────────────────────────────────┐
│                    API 层 (FastAPI)                                │
│  ┌───────┐ ┌──────────┐ ┌───────────┐ ┌─────────┐ ┌──────────┐  │
│  │ 搜索   │ │ 爬取      │ │ 邮件生成   │ │ LLM 验证│ │ 公司查询  │  │
│  │(论文   │ │(论文      │ │(发送+记录) │ │(batch   │ │          │  │
│  │+GitHub)│ │ +GitHub)  │ │           │ │ verify) │ │          │  │
│  └───────┘ └──────────┘ └───────────┘ └─────────┘ └──────────┘  │
└────────────────────────┬─────────────────────────────────────────┘
                         │
┌────────────────────────┴─────────────────────────────────────────┐
│                   服务层                                            │
│  ┌──────────┐ ┌──────────┐ ┌───────────┐ ┌───────────────┐       │
│  │ LLM 服务  │ │ 邮箱提取  │ │ 公司推断   │ │ 分类筛选       │       │
│  │(opencode)│ │(PDF解析) │ │(domain→co)│ │               │       │
│  └──────────┘ └──────────┘ └───────────┘ └───────────────┘       │
└────────────────────────┬─────────────────────────────────────────┘
                         │
┌────────────────────────┴─────────────────────────────────────────┐
│                   数据层                                            │
│  ┌───────────────────────────────┐  ┌──────────────────────────┐ │
│  │ PostgreSQL 16 + pgvector       │  │ 外部 API                 │ │
│  │ (papers/authors/github_authors │  │ (S2 / arXiv / GitHub /  │ │
│  │  outreach_records/categories)  │  │  SMTP / DashScope)      │ │
│  └───────────────────────────────┘  └──────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

## 2. 技术选型

| 层 | 技术 | 用途 |
|----|------|------|
| 前端 | Next.js 14 + Tailwind CSS | SPA |
| 后端 | Python FastAPI + uvicorn | API 服务 |
| 数据库 | PostgreSQL 16 + pgvector | 结构化 + 向量搜索 |
| LLM | opencode serve + deepseek-v4-flash-free | 邮件生成 + 候选人验证 |
| Embedding | DashScope text-embedding-v4 | 论文向量化 |
| 邮件 | smtplib (QQ邮箱 SMTP) | 发送开发信 |
| GitHub | GitHub REST API v3 | 爬取仓库/提交/用户 |
| 学术 | S2 API / arXiv API | 爬取论文/作者 |

## 3. 数据库设计

### 3.1 论文相关表

#### authors（论文作者）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID PK | |
| name | TEXT | 姓名 |
| s2_author_id | TEXT UK | S2 作者 ID |
| institution_id | UUID FK | 所属机构 |
| email | TEXT | 邮箱 |
| email_status | TEXT | available / inferred / missing |
| email_source | TEXT | s2_api / arxiv_pdf / manual |
| email_verified | BOOLEAN | 是否经过姓名验证 |
| keywords | TEXT[] | 研究方向标签 |
| paper_count / citation_count / h_index | INT/FLOAT | 学术指标 |
| **inferred_company** | TEXT | 邮箱域名推断的公司 |
| s2_raw | JSON | S2 原始数据 |
| last_updated | TIMESTAMPTZ | |

#### papers（论文）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID PK | |
| title / abstract | TEXT | |
| doi / arxiv_id | TEXT UK | 唯一标识 |
| venue / year | TEXT / INT | 发表信息 |
| citation_count | INT | |
| embedding | vector(1024) | 向量表示 |
| topics | TEXT[] | |
| created_at | TIMESTAMPTZ | |

#### author_papers

| 字段 | 类型 | 说明 |
|------|------|------|
| author_id / paper_id | UUID FK | 联合主键 |
| author_order | INT | 作者排序 |
| author_email | TEXT | 该论文中该作者使用的邮箱 |

### 3.2 GitHub 相关表

#### github_authors（GitHub 贡献者）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID PK | |
| email | TEXT UK | 唯一标识，按邮箱去重 |
| name | TEXT | 姓名 |
| github_id / github_username | INT / TEXT | GitHub 唯一标识 |
| github_url / avatar_url | TEXT | 个人页/头像 |
| company | TEXT | GitHub profile 中的公司 |
| blog / location / bio | TEXT | GitHub profile 信息 |
| search_query | TEXT | 爬取时使用的搜索词 |
| search_mode | TEXT | topic / name |
| repo_names | TEXT[] | 参与过的仓库名列表 |
| repos | JSON | 仓库详情 {name→{description,stars,url}} |
| commit_count | INT | 总提交数 |
| sub_category | TEXT | 归属的技术子类 |
| llm_verified | BOOLEAN | LLM 验证结果 |
| llm_evaluation | TEXT | LLM 评价 |
| llm_match_reason | TEXT | LLM 匹配理由 |
| **inferred_company** | TEXT | 邮箱域名推断的公司 |
| **verified_at** | TIMESTAMPTZ | 最近验证时间 |
| last_updated | TIMESTAMPTZ | |

#### github_repo_state（爬取状态跟踪）

| 字段 | 类型 | 说明 |
|------|------|------|
| repo_full_name | TEXT PK | 仓库全名 |
| newest_sha / oldest_sha | TEXT | 最新/最旧 commit SHA |
| oldest_date | TIMESTAMPTZ | 最旧 commit 日期 |
| processed_count | INT | 已处理 commit 数 |
| last_checked | TIMESTAMPTZ | 最后检查时间 |

### 3.3 邮件相关表

#### outreach_records

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID PK | |
| batch_id | UUID | 同一次发送的批次 ID |
| job_id | UUID FK | 关联的岗位 |
| author_id | UUID | 候选人 ID |
| candidate_name / candidate_email / candidate_affiliation | TEXT | |
| candidate_topics | TEXT[] | |
| papers_used | JSON | 生成的引用论文 |
| outreach_subject | TEXT | 邮件标题 |
| outreach_body | TEXT | 邮件正文 |
| target_company / target_role | TEXT | |
| sent_at | TIMESTAMPTZ | |
| status | TEXT | draft / sent / failed |
| error_message | TEXT | |

### 3.4 分类表

#### talent_categories / author_categories / author_category_log

分类采用三级结构：大类 → 子类 → 论文/作者映射。共 22 个技术子类。

### 3.5 pgvector 配置

```sql
CREATE EXTENSION vector;
ALTER TABLE papers ADD COLUMN embedding vector(1024);
CREATE INDEX ON papers USING hnsw (embedding vector_cosine_ops);
ALTER TABLE papers ADD COLUMN search_tsv tsvector
  GENERATED ALWAYS AS (to_tsvector('english', coalesce(title,'') || ' ' || coalesce(abstract,''))) STORED;
CREATE INDEX ON papers USING gin (search_tsv);
```

---

## 4. API 设计

### 4.1 论文搜索

```
POST /api/search
入参: { query, page, page_size, email_filter, category, sub_category, company }
出参: { total, results: [{ id, name, affiliation, email, topics, paper_count, citation_count, h_index, email_verified, inferred_company, recent_papers }], search_mode }
搜索策略: 全文搜索 → 向量搜索 → S2 实时搜索（自动降级）
```

### 4.2 论文爬取

```
POST /api/crawl
入参: { source: "s2"|"arxiv", query, max_papers, year_from, year_to, sub_category, skip_embedding }
出参: { status: "running", message }
```

### 4.3 GitHub 搜索

```
POST /api/github/search
入参: { query, page, page_size, email_filter, verify_filter, company, sub_category, sort_by }
出参: { total, results: [{ id, name, email, github_username, company, bio, repos, commit_count, llm_verified, llm_evaluation, llm_match_reason, inferred_company, sub_category, verified_at }] }
```

### 4.4 GitHub 爬取

```
POST /api/crawl/github
入参: { query, search_mode, max_people, max_repos, sub_category, filter_chinese, auto_verify }
出参: { status: "running", message }
增量逻辑: 通过 github_repo_state 表跟踪每个仓库的处理进度
```

### 4.5 GitHub LLM 验证

```
POST /api/github/verify
入参: { candidate_ids, sub_category, re_verify, browser }
出参: { status: "running", message }
```

验证流程：读取 `prompts/github_verify_prompt.txt` → split `=== 输入数据 ===` → 前半 system + 后半填入候选人数据 → 调 LLM → 解析 JSON 响应 → 写 `llm_verified`/`llm_evaluation`/`llm_match_reason`/`verified_at`

### 4.6 邮件生成 + 发送

```
POST /api/outreach/generate
入参: { candidate_ids, source: "papers"|"github", target_company, target_role, jd }
出参: { batch_id, drafts: [{ record_id, candidate_id, candidate_name, subject, body }] }

POST /api/outreach/send
入参: { candidate_ids, source, target_company, target_role, jd, user_email, user_name }
出参: { task_id, status, total }

GET /api/outreach/tasks/{task_id}
GET /api/outreach/records
POST /api/outreach/jobs
```

### 4.7 公司列表

```
GET /api/companies
出参: { companies: ["Intel", "NVIDIA", "Google", ...] }
数据来源: github_authors.company + github_authors.inferred_company + authors.inferred_company 去重
```

### 4.8 其他

```
GET /api/categories
GET /api/health
GET /api/candidates/{id}/papers
```

---

## 5. 提示词系统架构

所有提示词文件位于 `talentmap/prompts/`：

```
prompts/
├── outreach_prompt.txt             # 论文模式邮件生成
├── github_outreach_prompt.txt      # GitHub 模式邮件生成
└── github_verify_prompt.txt        # LLM 验证
```

### 5.1 模板格式

每个文件包含两部分，以 `=== 输入数据 ===` 为分隔：

```
B - Background
R - Role
O - Objectives
K - Key Results
E - Execution

=== 输入数据 ===

变量模板（如 {name}、{repos}、{papers}）
```

代码加载逻辑（以 github_outreach 为例）：

```python
_raw = _PROMPT_FILE.read_text()
_parts = _raw.split("=== 输入数据 ===")
SYSTEM_PROMPT = _parts[0].strip()          # → LLM system role
INPUT_TEMPLATE = _parts[1]                 # → 变量替换后 → LLM user role
```

### 5.2 变量替换

代码用 `.replace("{var}", value)` 注入实际数据：

| 模板变量 | 来源 | 说明 |
|----------|------|------|
| {name} | 候选人姓名 | |
| {repos} | 代码格式化 | GitHub 仓库列表（name ★stars 简介） |
| {papers} | 代码格式化 | 论文列表（标题 发表渠道 引用数 摘要） |
| {company} | GitHub profile | |
| {bio} | GitHub profile | |
| {commit_count} | 数据库 | |
| {llm_match_reason} | 数据库 | LLM 验证结果 |
| {keywords} | 论文作者 | |
| {paper_count}/{citation_count}/{h_index} | 数据库 | |
| {target_company}/{target_role}/{jd} | 用户输入 | |

### 5.3 邮件内容解析

LLM 返回格式支持两种，代码自动识别：

```
格式 A: **邮件标题：**xxxx\n\n**邮件正文：**\nxxxx
格式 B: 邮件标题：xxxx\n\n邮件正文：\nxxxx
```

解析逻辑在 `outreach.py::_parse_letter()`，正则提取标题和正文后分开落库。

---

## 6. 数据流

### 6.1 论文搜索

```
[用户输入 query]
  → 全文搜索 (tsvector) ──→ 有结果? → 返回
  → 向量搜索 (pgvector) ──→ 有结果? → 返回
  → S2 API 实时搜索 → 异步入库 → 返回
```

### 6.2 GitHub 爬取 + 验证

```
[用户触发爬取]
  → GitHub Search API 搜索仓库（按 stars 排序）
  → 遍历仓库，增量检查（github_repo_state）
  → 拉取 commits（2024 年至今）
  → 提取去重作者（按邮箱，排除 noreply）
  → 可选：中文名过滤
  → Upsert github_authors（按邮箱去重）
  → 拉取 GitHub profile 补充信息
  → 可选：LLM 自动验证
```

### 6.3 邮件生成

```
[用户勾选候选人 → 点击"生成"]
  → 根据 source (papers|github) 读取不同 prompt 文件
  → split "=== 输入数据 ===" → system + template
  → 替换模板变量
  → 调 opencode LLM → 返回邮件文本
  → _parse_letter() 解析标题 + 正文
  → 写入 outreach_records（status=draft）
  → UI 显示预览
```

---

## 7. 目录结构

```
talentmap/
├── frontend/                   # Next.js 14
│   ├── app/page.tsx            # 主页面（双标签页 + 筛选 + 分页）
│   ├── components/
│   │   ├── SearchBar.tsx       # 搜索框
│   │   ├── CandidateCard.tsx   # 论文候选人卡片
│   │   ├── GithubCandidateCard.tsx  # GitHub 候选人卡片
│   │   ├── CategorySidebar.tsx # 分类侧边栏
│   │   ├── ActionBar.tsx       # 操作栏（批量生成/发送）
│   │   └── EmailPreview.tsx    # 邮件预览/编辑
│   └── lib/
│       ├── api.ts              # API 调用封装
│       └── types.ts            # TypeScript 类型定义
│
├── backend/                    # FastAPI
│   ├── api/
│   │   ├── search.py           # 论文搜索
│   │   ├── search_github.py    # GitHub 搜索
│   │   ├── crawl.py            # 论文爬取
│   │   ├── crawl_github.py     # GitHub 爬取
│   │   ├── verify_github.py    # LLM 验证
│   │   ├── outreach.py         # 邮件生成/发送
│   │   ├── companies.py        # 公司列表
│   │   ├── categories.py       # 分类
│   │   └── candidates.py       # 候选人详情
│   ├── services/
│   │   ├── llm_service.py      # LLM 调用（opencode + OpenAI 兼容）
│   │   ├── company_mapper.py   # 邮箱域名→公司映射
│   │   ├── github_verifier.py   # LLM 验证逻辑
│   │   ├── github_client.py    # GitHub API 客户端
│   │   ├── s2_client.py        # S2 API 客户端
│   │   ├── arxiv_client.py     # arXiv API 客户端
│   │   ├── email_extractor.py  # PDF 邮箱提取
│   │   ├── search_service.py   # 搜索（全文/向量）
│   │   └── embedding_service.py# 向量生成
│   └── models/
│       └── database.py         # SQLAlchemy 模型
│
├── prompts/                    # LLM 提示词（用户可直接编辑）
│   ├── outreach_prompt.txt
│   ├── github_outreach_prompt.txt
│   └── github_verify_prompt.txt
│
├── docker-compose.yml
└── doc/                        # 文档
    ├── PRD.md
    ├── ARCHITECTURE.md
    ├── EMAIL_PIPELINE.md
    ├── GITHUB_SEARCH_KEYWORDS.md
    ├── PAPER_SEARCH_KEYWORDS.md
    ├── llm_category_list.json
    ├── designs/                # 功能设计文档（归档）
    └── plans/                  # 实施计划（归档）
```

---

## 8. 部署

### 8.1 环境变量

```bash
DATABASE_URL=postgresql+asyncpg://talentmap@localhost:5432/talentmap
LLM_PROVIDER=opencode
OPENCODE_URL=http://localhost:4096
OPENCODE_MODEL=opencode/deepseek-v4-flash-free
DASHSCOPE_API_KEY=sk-xxx
EMBEDDING_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4
S2_API_KEY=sk-xxx
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SMTP_USER=xxx@qq.com
SMTP_PASSWORD=xxx
EXTERNAL_API_QPS=10
EXTERNAL_API_RETRY=3
```

### 8.2 LLM 依赖

opencode server 提供免费模型 deepseek-v4-flash-free。本项目通过 HTTP API 调用：

```
POST /session          # 创建会话（复用池）
POST /session/{id}/message  # 发送消息
DELETE /session/{id}   # 关闭会话
```

固定端口 4096，session 复用上限 5 次后自动轮换。

---

## 9. 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v1.0 | 2026-05-16 | MVP 初版（仅论文模式） |
| v1.5 | 2026-06-01 | +GitHub 爬取、LLM 验证、公司推断、模板提示词、双标签页、筛选增强 |
