# 作者-论文关联展示增强 & 数据分级策略 设计文档

## 背景

TalentMap 系统中作者(authors)和论文(papers)通过 `author_papers` 中间表建立多对多关系。现有问题：
1. 作者详情/搜索列表中只展示 TOP 3 论文（按引用数排序），用户需要看到该作者的完整论文列表
2. 部分作者没有邮箱，需要明确数据保存策略和后续补邮箱的路线

## 决策 1：Schema 不变

**不在 authors 表中增加 paper_id 字段。** 当前 `author_papers` 多对多关联设计是正确的：
- 一个作者有多篇论文，一篇论文有多个作者
- 中间表支持 author_order、author_email 等附加信息
- 所有关联查询已通过 JOIN 实现

## 决策 2：增强论文返回（去 LIMIT + 按年份排序）

将以下四个位置的 `.limit(3)` 去掉，并按 `year DESC` 排序（展示最新论文，而非引用最高的论文）：

| 文件 | 函数 | 改动 |
|------|------|------|
| `services/search_service.py` | `_enrich_papers()` | LIMIT 3 → 无限制，按 year DESC |
| `api/search.py` | `_enrich_author()` | LIMIT 3 → 无限制，按 year DESC |
| `api/search.py` | `_search_by_category()` | LIMIT 3 → 无限制，按 year DESC |
| `api/candidates.py` | `get_candidate()` | LIMIT 3 → 无限制，按 year DESC |

注意：`api/candidates.py` 中已有独立的 `GET /api/candidates/{id}/papers` 端点（返回 50 篇），所以详情页已有完整论文接口。本次改动让 `get_candidate()` 也返回全部论文，与独立端点保持一致。

## 决策 3：数据分级策略（全量保存）

| 等级 | 条件 | 处理 |
|------|------|------|
| A 级 | 有邮箱 (found/verified) | 完整保存，外联优先 |
| B 级 | 可能找到邮箱（有 DOI/arXiv） | 全量保存，标记待补邮箱 |
| C 级 | 无渠道找邮箱 | 全量保存，标记 low_priority |

**补邮箱渠道路线图：**
- P0: PDF 全文邮箱提取（已有 `email_extractor.py`，需补 PDF 下载）
- P1: Semantic Scholar 增量更新
- P2: GitHub 公开 profile 搜索
- P3: 机构主页爬虫

## 不变的部分

- `author_papers` 表结构不变
- 搜索和分类 API 的响应结构不变（只增加更多论文条目）
- 独立论文列表端点 `GET /api/candidates/{id}/papers` 不变
