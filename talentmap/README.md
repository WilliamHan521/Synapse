# TalentMap — AI 高端人才寻访工具

## 启动

```bash
# 后端
cd backend && uvicorn main:app --reload --port 8000

# 前端
cd frontend && npm run dev
```

## 核心流程

```
搜索候选人 → 勾选 → 生成邮件草稿 → 预览/编辑/保存 → 发送
```

## API 端点

### 搜索
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/search` | 全文搜索 → 向量搜索 → S2 实时（逐级降级） |
| POST | `/api/crawl` | 从 S2 爬取论文和作者 |

### 外联（Outreach）
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/outreach/generate` | 批量生成邮件草稿，落库 status=draft |
| PUT | `/api/outreach/drafts/{id}` | 保存用户对草稿的编辑 |
| POST | `/api/outreach/send` | 有 draft 则直接发，无则生成+发 |
| GET | `/api/outreach/tasks/{id}` | 查询发送任务进度 |
| GET | `/api/outreach/records` | 查询外联记录 |

### 邮件生成参数
```json
{
  "candidate_ids": ["uuid"],
  "target_company": "ByteDance",
  "target_role": "Senior Researcher",
  "jd": "负责 LLM 安全对齐研究...",
  "requirements": "有顶会论文优先"
}
```

## 数据补充脚本
```bash
# 补充缺失的论文摘要
python scripts/backfill_abstracts.py --all

# 补充缺失的向量嵌入
python scripts/backfill_embeddings.py --all
```

## 状态流转
```
draft（草稿） → sent（已发送） / failed（发送失败）
```
