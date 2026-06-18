# 论文候选人 LLM 验证功能 设计文档

## 背景

TalentMap 已实现 GitHub 候选人的 LLM 验证（github_verifier.py），但论文候选人（authors 表）缺乏类似的智能评估能力。用户无法判断论文候选人与目标职位的匹配度，只能人工浏览论文列表做判断。

本次设计的目标是：**为论文候选人增加 LLM 智能验证**，包括数据模型增强、验证管道建设、前端展示改造。

## 数据模型变更

### Authors 表新增字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `affiliations` | ARRAY(Text) | S2 返回的作者机构列表 |
| `homepage_url` | Text, nullable | 作者个人主页 |
| `llm_verified` | Boolean, nullable | 是否通过 LLM 验证 |
| `llm_evaluation` | Text, nullable | LLM 详细评价 |
| `llm_match_reason` | Text, nullable | 匹配/不匹配的具体证据 |
| `llm_score` | Integer, nullable | 匹配度 0-100 |
| `skill_tags` | JSON, default={} | 中英文技能标签 |
| `verified_at` | DateTime(timezone), nullable | 验证时间 |

### Papers 表新增字段

| 字段 | 类型 | 说明 | 来源 |
|------|------|------|------|
| `publication_types` | ARRAY(Text), default=[] | 如 ["Conference"] | S2 API |
| `tldr` | Text, nullable | S2 自动短摘要 | S2 API |
| `arxiv_comment` | Text, nullable | 录用信息，如 "Accepted to CVPR 2024" | arXiv XML |
| `arxiv_categories` | ARRAY(Text), default=[] | 如 ["cs.CV", "cs.GR"] | arXiv XML |
| `arxiv_doi` | Text, nullable | DOI | arXiv XML |
| `published_date` | DateTime(timezone), nullable | 提交日期 | arXiv XML |

### 计数逻辑修复

当前 `citation_count` 和 `h_index` 只在首次创建 Author 时从 S2 写入，后续新增论文不会更新。

**修复方案**：在 `ingest_author()` 中，每次关联论文时，用 S2 的最新数据覆盖这两个字段。

## S2 API 字段扩展

```python
# 当前
"fields": "paperId,title,abstract,year,authors,externalIds,citationCount,venue,..."

# 改为
"fields": "paperId,title,abstract,year,authors.authorId,authors.name,authors.affiliations,externalIds,citationCount,venue,fieldsOfStudy,publicationTypes,openAccessPdf,tldr"
```

关键变更：`authors` → `authors.authorId,authors.name,authors.affiliations`（获取每位作者的机构信息），新增 `publicationTypes`、`tldr`。

## arXiv XML 解析扩展

`_parse_arxiv_xml()` 新增提取：

| XML 路径 | 目标字段 | 示例值 |
|----------|---------|--------|
| `entry/arxiv:comment` | `arxiv_comment` | "Accepted to CVPR 2024, 15 pages" |
| `entry/atom:category/@term` | `arxiv_categories` | ["cs.CV", "cs.GR"] |
| `entry/arxiv:doi` | `arxiv_doi` | "10.1234/example" |
| `entry/atom:published` | `published_date` | "2024-01-15T18:30:00Z" |

## LLM 验证管道

### 候选人画像构建（LLM 输入）

画像结构对标 GitHub 验证的 `_build_candidate_text()`，但使用论文特有数据：

```
[候选人概览]
姓名：张三
机构：Tsinghua University
主页：https://...
h-index：12 | 总引用：3,200 | 论文数：25
技术标签：[计算机视觉, 3D重建, NeRF]
推断公司：Tsinghua University

[来源论文]
标题：NeRF: Neural Radiance Fields
Venue：CVPR (Conference) 2020
引用：4,500
TL;DR：A method for novel view synthesis using neural radiance fields
摘要(500字)：We present a method that achieves state-of-the-art results for ...

[代表作 TOP 10]
1. Mip-NeRF 360 — CVPR 2022 (引用: 1,200)
2. Instant NGP — SIGGRAPH 2022 (引用: 800)
3. ...
```

原则：
- 不包含整篇论文内容（避免 token 过长）
- 来源论文的摘要限制 500 字
- 代表作只显示 title + venue + year + 引用数

### 提示词模板（B-ROKE 格式）

文件：`prompts/paper_verify_prompt.txt`

```
B - Background
系统会从学术论文数据中提取候选人的发表记录、引用指标和研究方向，
你需要精准判断该候选人是否符合指定【目标公司与职位 JD】的要求。

R - Role
你是一位拥有 10 年经验的资深技术猎头，擅长从学术发表记录中评估候选人。

O - Objectives
1. 分析候选人的研究方向、论文质量、技术栈，判断与 JD 的匹配度（0-100 分）
2. 输出结构化的 JSON 评估报告

K - Key Results
{
  "score": 85,
  "verified": true/false,
  "match_reason": "判断依据（50字以内）",
  "evaluation": "综合评价（200字以内）",
  "cn_tags": ["中文标签"],
  "en_tags": ["English Tag"]
}

E - Execution
- score >= 60 且 verified = true（尽量通过原则）
- 拒绝幻觉，match_reason 必须引用原文
- 技能标签必须是纯粹的硬技术词汇，不能包含公司名/泛泛之词

=== 输入数据 ===
目标公司：{{targetCompany}}
目标职位：{{targetRole}}
职位 JD：{{jd}}
候选人数据：
{{candidate_data}}
```

### 新增文件

| 文件 | 职责 |
|------|------|
| `prompts/paper_verify_prompt.txt` | B-ROKE 提示词（对标 github_verify_prompt.txt） |
| `services/paper_verifier.py` | `verify_paper_candidate()` — 构建画像 → 调 LLM → 解析 JSON（对标 github_verifier.py） |
| `api/verify_paper.py` | `POST /api/paper/verify-one` 同步验证 + `POST /api/paper/verify` 异步批量（对标 verify_github.py） |

### API 端点

```
POST /api/paper/verify-one
{
  "author_id": "uuid",
  "target_company": "xxx科技",
  "target_role": "高级算法工程师",
  "jd": "负责3D视觉算法研发，熟悉NeRF等相关技术..."
}

→ 200 OK
{
  "verified": true,
  "score": 85,
  "match_reason": "研究方向为三维重建（NeRF），与JD中'3D视觉算法'高度匹配",
  "evaluation": "候选人在CVPR/SIGGRAPH等顶会发表多篇NeRF相关论文，技术栈与JD吻合",
  "cn_tags": ["三维重建", "神经辐射场", "计算机视觉"],
  "en_tags": ["3D Reconstruction", "NeRF", "Computer Vision"]
}
```

## 前端变更

### CandidateCard 改造

参考 `GithubCandidateCard` 的设计模式，对 `CandidateCard` 做以下增强：

| 项目 | 当前 | 变更后 |
|------|------|--------|
| 指标标签 | 英文图标（papers/citations/h-index） | 中文+图标（论文/引用/h指数/邮箱） |
| 论文展示 | 仅前 3 篇 title | 前 3 篇 + 摘要片段 + 引用数 + 总论文数 |
| LLM 验证结果 | 无 | ✅ 绿色通过 / ⚠️ 黄色未通过 横幅 |
| 技能标签 | 无 | ✅ 中英文标签（参考 GithubCandidateCard） |
| 新增按钮 | 无 | ✅ 🧪 验证按钮 |

### 卡片结构（最终确认）

```
┌──────────────────────────────────────────────────┐
│ 👤 张三  [Tsinghua Univ.]  [推断公司]  [h指数:12] │
│ 📧 zhang.san@tsinghua.edu.cn ✅                   │
│ 📄 论文: 25  📊 引用: 3,200  🏆 h指数: 12  ✅ 有  │
│                                                   │
│ ┌─ ✅ AI 验证通过 · 匹配度 85/100 ──────────────┐ │
│ │ Bio中提及"NeRF-based 3D reconstruction"...    │ │
│ │ 候选人从事三维重建方向研究多年...             │ │
│ └────────────────────────────────────────────────┘ │
│                                                   │
│ [3D Reconstruction] [NeRF] [三维重建] [神经辐射场] │
│                                                   │
│ 📄 代表作（共25篇，展示前3篇）                     │
│ NeRF: Neural Radiance Fields — CVPR 2020          │
│   引用: 4,500 | We present a method that...       │
│ Mip-NeRF 360 — CVPR 2022 (引用: 1,200)            │
│ Instant NGP — SIGGRAPH 2022 (引用: 800)           │
│                                                   │
│ 📌 来源论文：NeRF（通过本文发现该候选人）          │
│                              [生成] [发送] [🧪验证] │
└──────────────────────────────────────────────────┘
```

## 实施计划

### Phase 1：数据层（2 天）

1. 数据库迁移：Authors 表新增字段（affiliations, homepage_url, 验证相关字段）
2. 数据库迁移：Papers 表新增字段（publication_types, tldr, arxiv 相关字段）
3. S2 API 字段扩展（authors.affiliations, tldr, publicationTypes）
4. arXiv XML 解析扩展（comment, category, doi, published_date）
5. 计数逻辑修复（citation_count / h_index 增量更新）

### Phase 2：验证层（2 天）

6. 编写 `prompts/paper_verify_prompt.txt`（B-ROKE 提示词）
7. 实现 `services/paper_verifier.py`（画像构建 + LLM 调用 + JSON 解析）
8. 实现 `api/verify_paper.py`（API 端点）
9. 实现 `ingest_author()` 中的来源论文标记（用于后续画像展示）

### Phase 3：展示层（1 天）

10. 前端 `CandidateCard` 改造（中文指标、论文列表增强、验证结果、技能标签、验证按钮）
11. `types.ts` Candidate 接口更新（新增验证相关字段）
12. 主页面接入验证 API

### Phase 4：测试（1 天）

13. 后端测试（paper_verifier 单元测试 + API 集成测试）
14. 前端测试（卡片渲染 + 交互）
