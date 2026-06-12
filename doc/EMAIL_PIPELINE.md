# 邮箱获取管线

> 版本: v1.1  
> 最后更新: 2026-05-28  
> 涉及文件: `api/crawl.py`, `services/email_extractor.py`, `services/arxiv_client.py`, `services/ingestion.py`, `scripts/backfill_author_emails.py`

---

## 1. 数据源

| 来源 | 说明 | 可靠性 |
|------|------|--------|
| **arXiv PDF** | 论文 PDF 前三页提取邮箱 | **唯一可靠的邮箱来源** |
| **S2 API paper search** | 论文搜索 `authors[].email` 字段（偶有出现） | 偶尔可用 |
| **S2 API get_author** | 没有 `email` 字段，`affiliations` 也不含邮箱 | ❌ 不可用 |

所有邮箱绝大多数来自 arXiv PDF。S2 paper search 的 `authors` 数组偶尔带 `email` 字段，已在 `ingest_author` 中捕获。

---

## 2. 邮箱提取策略

### 2.1 PDF 文本获取 — `fetch_pdf_first_page_text()`

```python
# arxiv_client.py
doc = fitz.open(stream=resp.content, filetype="pdf")
texts = []
for page_num in range(min(3, len(doc))):
    texts.append(doc[page_num].get_text())
text = "\n".join(texts)
return text[:10000] if len(text) > 10000 else text
```

- 扫描 PDF **前 3 页**（原来仅第 1 页）
- 截取前 **10000 字符**（原来 5000）

### 2.2 保守模式 — `extract_confirmed_email()`

```python
CORRESPONDING_PATTERNS = [
    r"\*.*corresponding.*author.*?:?\s+(email@...)",
    r"correspondence.*?:?\s+(email@...)",
    r"E\-?mail.*?:?\s+(email@...)",
    r"\*(email@...)",  # arXiv * 星号标记邮箱
]
```

- 只在 PDF 中有明确通讯作者标记时返回邮箱
- 返回的邮箱直接走姓名验证

### 2.3 全量模式 — `extract_all_emails()`

```python
EMAIL_PATTERN = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"

def extract_all_emails(text):
    """返回 PDF 文本中所有去重邮箱"""
    seen = set()
    for e in EMAIL_PATTERN.findall(text):
        if e not in seen:
            seen.add(e)
            result.append(e)
    return result
```

- 提取 PDF 中 **所有去重邮箱**
- 每个邮箱逐一与所有作者做姓名匹配
- 不匹配的走兜底（给任意无邮箱作者）

### 2.4 去重

保守模式找到的邮箱加入 `seen` 集合，全量模式遍历时跳过已处理的邮箱，以保守模式为准。

---

## 3. 姓名验证

### 3.1 `_email_matches_name(email, author_name)`

```python
def _email_matches_name(email: str, author_name: str) -> bool:
    local_clean = re.sub(r'[._\-\d]', '', email.split("@")[0].lower())
    return any(part in local_clean for part in author_name.strip().lower().split())
```

取出邮箱 `@` 前的部分，去掉 `._-` 和数字，检查作者姓名中的**任意单词**（姓氏或名字）是否出现在其中。

**示例：**

| 邮箱 | 作者名 | 结果 | 原因 |
|------|--------|------|------|
| `yanxi.chen@lab.edu` | Yanxi Chen | ✅ | `yanxi` 和 `chen` 都在 `yanxichen` |
| `cheny@lab.edu` | Yanxi Chen | ✅ | `chen` 在 `cheny` |
| `john.smith@corp.com` | Yanxi Chen | ❌ | `yanxi` 和 `chen` 都不在 `johnsmith` |
| `wei@tsinghua.edu.cn` | Wei Zhang | ✅ | `wei` 在 `wei` |

---

## 4. 邮箱分配规则

每篇论文处理时，`_assign_paper_emails` 依次执行：

```
INPUT: pdf_text, author_objs[(order, Author, name)]

STEP 1: 保守模式 — extract_confirmed_email(pdf_text)
  └─ 调用 _assign_single(email, verified=True)
      ├─ 姓名匹配 → 写该作者 Author.email (first-wins, email_verified=TRUE)
      │              写 AuthorPaper.author_email
      ├─ 不匹配 → 找同论文无邮箱作者 → 写 (first-wins, email_verified=FALSE)
      └─ 全有邮箱 → 仅写最后一作 AuthorPaper.author_email

STEP 2: 全量模式 — extract_all_emails(pdf_text) 逐一处理
  └─ 已去重的 email → 调用 _assign_single(email, verified=False)
      ├─ 姓名匹配 → 写该作者 Author.email (first-wins, email_verified=TRUE)
      ├─ 不匹配 → 找同论文无邮箱作者 → 写 (first-wins, email_verified=FALSE)
      └─ 全有邮箱 → 仅写最后一作 AuthorPaper.author_email

注：email_verified 在姓名匹配成功时始终设为 TRUE。
    回填脚本与爬取共用同一套 _assign_single 逻辑。
```

**三条核心原则：**

1. **first-wins**：一个作者一旦有了邮箱，不会再被覆盖
2. **email_verified 始终有值**：姓名匹配成功 → `TRUE`，兜底分配 → `FALSE`
3. **所有邮箱都保留**：分配给任意一个无邮箱作者或写入 `AuthorPaper.author_email`，你来判断

---

## 5. 数据落盘

### 5.1 数据库表

#### `authors` 表

| 字段 | 类型 | 说明 |
|------|------|------|
| `email` | Text | 作者邮箱（优先选用此字段） |
| `email_status` | Text | `found` / `missing` |
| `email_source` | Text | `arxiv_pdf` / `s2_api` |
| `email_verified` | Boolean | `TRUE` = 姓名验证通过，`FALSE` = 兜底分配 |

#### `author_papers` 表

| 字段 | 类型 | 说明 |
|------|------|------|
| `author_email` | Text | 该论文中该作者对应的邮箱（可追溯来源） |

### 5.2 写入时机

| 场景 | `Author.email` | `Author.email_verified` | `AuthorPaper.author_email` |
|------|----------------|-------------------------|---------------------------|
| 姓名匹配成功 | 首次写入（first-wins） | `TRUE` | 始终写入 |
| 兜底分配（无邮箱作者） | 首次写入（first-wins） | `FALSE` | 始终写入 |
| 全都有邮箱了 | 不写 | - | 写入最后一作 |
| S2 paper search 偶发 email | 首次写入（first-wins） | `FALSE`（无法姓名验证） | 不写 |

### 5.3 搜索 API 输出

```json
{
  "id": "uuid",
  "name": "Yanxi Chen",
  "email": "yanxi.chen@lab.edu",
  "email_verified": true,
  "has_email": true,
  "email_status": "found"
}
```

搜索时的 `email_filter` 参数：

| 值 | 筛选条件 | 预期数量 |
|----|----------|----------|
| `all` | 不过滤 | 全部 |
| `any` | `email IS NOT NULL AND email != ''` | **374** |
| `verified` | `email_verified = TRUE` | **259** |

---

## 6. 完整数据流

```
curl 爬取请求（含 source / query / sub_category / sub_category）
  ↓
_process_crawl_task()
  ↓
paper = ingest_paper(session, paper_data)
  ↓
ingest_author(session, auth_data, paper_id):
  ├─ 按 s2_author_id 去重
  └─ S2 author 带 email → 写入 Author.email (first-wins)
  ↓
if paper.arxiv_id:
  pdf_text = fetch_pdf_first_page_text(arxiv_id)  ← 前 3 页，10000 字符
  ↓
  最新代码使用 _assign_paper_emails():
  ├─ email_c = extract_confirmed_email(pdf_text)  ← 保守
  ├─ all_emails = extract_all_emails(pdf_text)     ← 全量
  ├─ 遍历每个 email → _assign_single():
  │   ├─ 姓名匹配 → Author.email (verified=True) + AuthorPaper
  │   ├─ 不匹配   → 找无邮箱者 → Author.email (verified=False) + AuthorPaper
  │   └─ 全有邮箱 → 仅 AuthorPaper
  ↓
_save_paper_categories(session, paper_id, sub_category)
  ↓
commit
```

---

## 7. 回填脚本

```bash
# 回填所有历史论文的邮箱
python3 scripts/backfill_author_emails.py

# 单独回填 email_verified 标记（仅当需要修复时）
python3 scripts/backfill_email_verified.py
```

`scripts/backfill_author_emails.py` 与爬取共用同一套 `_assign_single` 逻辑：
- 保守模式 `email_c` → `_assign_single(verified=True)`
- 全量模式 `all_emails` → `_assign_single(verified=False)`（姓名匹配成功时自动升级为 TRUE）
- `email_verified` 在写入 `Author.email` 时同步设置，无需二次扫描

---

## 8. 风险说明

| 风险 | 说明 | 缓解措施 |
|------|------|----------|
| 保守模式找错人 | PDF 标记模糊时可能取错邮箱 | 走姓名验证后才写入 Author |
| 全量模式找错人 | 取到 PDF 内非作者的邮箱（编辑/致谢） | 姓名验证过滤 + 兜底到无邮箱作者 |
| S2 作者排序错误 | S2 作者顺序与论文实际不符 | 邮箱分配给任意姓名匹配者，不局限于最后一位 |
| 兜底分配错配 | 邮箱给了论文中另一个作者，名字不对应 | `email_verified = False` 标记，你来判断是否使用 |
| PDF 提取失败 | arXiv PDF 下载超时或解析失败 | 跳过该论文，下次爬取重试 |
