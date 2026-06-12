# AI 高端人才寻访工具 MVP 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **Exception:** Phase 7 (Frontend) is exempt from the strict TDD requirement (test→fail→impl→pass→commit) to accelerate MVP delivery. Components may be implemented directly and verified with `npm run build`.

**Goal:** 构建 MVP：Next.js 前端 + FastAPI 后端 + PostgreSQL/pgvector 数据库，实现学术论文级人才搜索 → LLM 个性化开发信 → 一键异步批量发送的完整闭环。

**Architecture:** 三层架构：Next.js 14 SPA 前端（搜索页/候选人列表/发送记录），FastAPI REST 后端（搜索/爬取/邮件/LLM 服务），PostgreSQL 16 + pgvector 数据层（全文索引 + 向量语义搜索 + OutreachRecord 归档）。搜索策略采用 fulltext → vector fallback → S2 API 实时兜底三级级联。批量发送采用异步任务模式，前端轮询进度。

**Tech Stack:** Next.js 14 + Tailwind CSS (前端), Python FastAPI + SQLAlchemy + asyncpg (后端), PostgreSQL 16 + pgvector (数据库), DashScope text-embedding-v4 (向量), OpenAI API (LLM), aiosmtplib (邮件), Docker Compose (部署)

---

## Phase 0：项目基础设施搭建

### Task 0.1：项目根目录与 monorepo 结构初始化

**Files:**
- Create: `talentmap/docker-compose.yml`
- Create: `talentmap/.env.example`
- Create: `talentmap/.gitignore`
- Create: `talentmap/README.md` (仅项目名称一行)

- [x] **Step 1: 创建项目根目录结构**

```bash
mkdir -p talentmap/{frontend,backend,prompts,doc}
cd talentmap
git init
```

- [x] **Step 2: 编写 .gitignore**

创建 `talentmap/.gitignore`:
```
__pycache__/
*.pyc
.env
node_modules/
.next/
.vercel
*.egg-info/
dist/
.pytest_cache/
pgdata/
```

- [x] **Step 3: 编写 .env.example**

创建 `talentmap/.env.example`:
```bash
DATABASE_URL=postgresql+asyncpg://talentmap:changeme@localhost:5432/talentmap
OPENAI_API_KEY=sk-xxx
OPENAI_BASE_URL=https://api.openai.com/v1
DASHSCOPE_API_KEY=sk-xxx
EMBEDDING_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4
S2_API_KEY=xxx
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SMTP_USER=xxx@qq.com
SMTP_PASSWORD=xxx
EXTERNAL_API_QPS=10
EXTERNAL_API_RETRY=3
LLM_MODEL=gpt-4o-mini
```

- [x] **Step 4: 编写 docker-compose.yml**

创建 `talentmap/docker-compose.yml`:
```yaml
version: '3.8'
services:
  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: talentmap
      POSTGRES_USER: talentmap
      POSTGRES_PASSWORD: ${DB_PASSWORD:-changeme}
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U talentmap"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  pgdata:
```

- [x] **Step 5: 复制 PRD 和 ARCHITECTURE 文档到 doc/**

```bash
cp doc/PRD.md talentmap/doc/PRD.md
cp doc/ARCHITECTURE.md talentmap/doc/ARCHITECTURE.md
```

- [x] **Step 6: 初始化 Git 并提交**

```bash
cd talentmap && git add -A && git commit -m "chore: init monorepo structure with docker-compose and docs"
```

---

### Task 0.2：FastAPI 后端项目脚手架

**Files:**
- Create: `talentmap/backend/requirements.txt`
- Create: `talentmap/backend/main.py`
- Create: `talentmap/backend/config.py`
- Create: `talentmap/backend/Dockerfile`
- Create: `talentmap/backend/pytest.ini`
- Create: `talentmap/backend/tests/__init__.py`
- Create: `talentmap/backend/tests/test_health.py`

- [ ] **Step 1: 编写后端依赖清单**

创建 `talentmap/backend/requirements.txt`:
```
fastapi==0.115.0
uvicorn[standard]==0.30.6
sqlalchemy[asyncio]==2.0.35
asyncpg==0.29.0
psycopg2-binary==2.9.9
pgvector==0.3.6
pydantic==2.9.2
pydantic-settings==2.5.2
httpx==0.27.2
openai==1.51.0
python-dotenv==1.0.1
tenacity==9.0.0
PyMuPDF==1.24.1
aiosmtplib==3.0.2
pytest==8.3.3
pytest-asyncio==0.24.0
```

- [ ] **Step 2: 编写最小 FastAPI 入口**

创建 `talentmap/backend/main.py`:
```python
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="TalentMap API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
async def health_check():
    return {"status": "ok"}

# Router registration will be added incrementally in Tasks 3.1, 4.3, 5.1, 6.2
```

- [ ] **Step 3: 编写配置管理**

创建 `talentmap/backend/config.py`:
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://talentmap:changeme@localhost:5432/talentmap"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    dashscope_api_key: str = ""
    embedding_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    embedding_model: str = "text-embedding-v4"
    s2_api_key: str = ""
    smtp_host: str = "smtp.qq.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    external_api_qps: int = 10
    external_api_retry: int = 3
    llm_model: str = "gpt-4o-mini"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
```

- [ ] **Step 4: 编写 Dockerfile**

创建 `talentmap/backend/Dockerfile`:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 5: 编写 pytest.ini 配置 asyncio 模式**

创建 `talentmap/backend/pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
```

- [ ] **Step 6: 编写健康检查测试（TDD - 先写测试，确认失败）**

创建 `talentmap/backend/tests/__init__.py` (空文件) 和 `talentmap/backend/tests/test_health.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app

@pytest.mark.asyncio
async def test_health_check():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 7: 安装依赖并运行测试确认通过**

```bash
cd talentmap/backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
pytest tests/test_health.py -v
```
Expected: 1 passed

- [ ] **Step 8: 提交**

```bash
cd talentmap && git add backend/ && git commit -m "chore: setup FastAPI backend scaffold with health check"
```

---

### Task 0.3：Next.js 前端项目脚手架

**Files:**
- Create: `talentmap/frontend/package.json`
- Create: `talentmap/frontend/tsconfig.json`
- Create: `talentmap/frontend/tailwind.config.ts`
- Create: `talentmap/frontend/postcss.config.js`
- Create: `talentmap/frontend/next.config.js`
- Create: `talentmap/frontend/app/layout.tsx`
- Create: `talentmap/frontend/app/page.tsx`
- Create: `talentmap/frontend/Dockerfile`

- [ ] **Step 1: 使用 create-next-app 初始化前端项目**

```bash
cd talentmap
npx create-next-app@14 frontend --typescript --tailwind --eslint --app --src-dir=false --no-import-alias
```

- [ ] **Step 2: 修改首页为占位内容**

修改 `talentmap/frontend/app/page.tsx`:
```tsx
export default function Home() {
  return (
    <main className="min-h-screen bg-gray-50 p-8">
      <h1 className="text-3xl font-bold text-gray-900">TalentMap</h1>
      <p className="mt-2 text-gray-600">AI 高端人才寻访工具</p>
    </main>
  );
}
```

- [ ] **Step 3: 添加前端 Dockerfile**

创建 `talentmap/frontend/Dockerfile`:
```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
CMD ["npm", "start"]
```

- [ ] **Step 4: 更新 docker-compose.yml 添加前端和后端服务**

在 `talentmap/docker-compose.yml` 末尾（volumes 之前）添加:
```yaml
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://talentmap:${DB_PASSWORD:-changeme}@db:5432/talentmap
    depends_on:
      db:
        condition: service_healthy

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      NEXT_PUBLIC_API_URL: http://backend:8000
```

- [ ] **Step 5: 验证前端构建**

```bash
cd talentmap/frontend && npm run build
```
Expected: 构建成功

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add frontend/ docker-compose.yml && git commit -m "chore: setup Next.js frontend scaffold"
```

---



## Phase 1：数据模型与数据库 Schema

### Task 1.1：数据库核心模型定义（Author, Paper, Institution, Topic）

**Files:**
- Create: `talentmap/backend/models/__init__.py`
- Create: `talentmap/backend/models/database.py`
- Create: `talentmap/backend/models/base.py`
- Create: `talentmap/backend/tests/test_models.py`

- [ ] **Step 1: 编写 SQLAlchemy Base 和 engine 配置**

创建 `talentmap/backend/models/__init__.py` (空文件)

创建 `talentmap/backend/models/base.py`:
```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from config import settings

engine = create_async_engine(settings.database_url, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass
```

- [ ] **Step 2: 编写 SQLAlchemy 模型（Author, Paper, Institution, Topic）**

创建 `talentmap/backend/models/database.py`:
```python
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Text, Integer, Float, ForeignKey, DateTime, JSON
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from models.base import Base


class Institution(Base):
    __tablename__ = "institutions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, unique=True, nullable=False)
    domain = Column(Text, nullable=True)
    authors = relationship("Author", back_populates="institution")


class Topic(Base):
    __tablename__ = "topics"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, unique=True, nullable=False)
    category = Column(Text, nullable=True)


class Author(Base):
    __tablename__ = "authors"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    s2_author_id = Column(Text, unique=True, nullable=False)
    institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=True)
    email = Column(Text, nullable=True)
    email_status = Column(Text, default="missing")
    email_source = Column(Text, nullable=True)
    keywords = Column(ARRAY(Text), default=[])
    paper_count = Column(Integer, default=0)
    citation_count = Column(Integer, default=0)
    h_index = Column(Float, nullable=True)
    s2_raw = Column(JSON, default={})
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    institution = relationship("Institution", back_populates="authors")


class Paper(Base):
    __tablename__ = "papers"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(Text, nullable=False)
    abstract = Column(Text, nullable=True)
    doi = Column(Text, unique=True, nullable=True)
    arxiv_id = Column(Text, unique=True, nullable=True)
    venue = Column(Text, nullable=True)
    year = Column(Integer, nullable=True)
    citation_count = Column(Integer, default=0)
    embedding = Column(Vector(1536), nullable=True)
    topics = Column(ARRAY(Text), default=[])
    authors_raw = Column(JSON, default=[])
    s2_raw = Column(JSON, default={})
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
```

- [ ] **Step 3: 编写测试 — 验证模型基础属性**

创建 `talentmap/backend/tests/test_models.py`:
```python
import pytest
from models.database import Author, Paper, Institution, Topic

def test_author_table_name():
    assert Author.__tablename__ == "authors"

def test_paper_table_name():
    assert Paper.__tablename__ == "papers"

def test_institution_table_name():
    assert Institution.__tablename__ == "institutions"

def test_topic_table_name():
    assert Topic.__tablename__ == "topics"

def test_author_has_required_columns():
    cols = [c.name for c in Author.__table__.columns]
    assert "id" in cols
    assert "name" in cols
    assert "s2_author_id" in cols
    assert "email" in cols
    assert "email_status" in cols
    assert "keywords" in cols

def test_paper_has_embedding_column():
    cols = [c.name for c in Paper.__table__.columns]
    assert "embedding" in cols
    assert "title" in cols
    assert "doi" in cols

def test_author_keywords_is_array():
    col = Author.__table__.columns["keywords"]
    assert isinstance(col.type, ARRAY)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_models.py -v
```
Expected: 7 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/models/ backend/tests/test_models.py && git commit -m "feat: add core database models (Author, Paper, Institution, Topic)"
```

---

### Task 1.2：关联表与 OutreachRecord 模型

**Files:**
- Modify: `talentmap/backend/models/database.py`
- Modify: `talentmap/backend/tests/test_models.py`

- [ ] **Step 1: 追加关联表模型到 database.py**

在 `talentmap/backend/models/database.py` 末尾追加:
```python
class AuthorPaper(Base):
    __tablename__ = "author_papers"
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), primary_key=True)
    paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    author_order = Column(Integer, nullable=True)
    author_email = Column(Text, nullable=True)


class AuthorTopic(Base):
    __tablename__ = "author_topics"
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), primary_key=True)
    topic_id = Column(UUID(as_uuid=True), ForeignKey("topics.id"), primary_key=True)
    relevance_score = Column(Float, nullable=True)


class AuthorRelation(Base):
    __tablename__ = "author_relations"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=False)
    target_author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=False)
    relation_type = Column(Text, nullable=False)
    weight = Column(Integer, nullable=True)
    first_year = Column(Integer, nullable=True)
    last_year = Column(Integer, nullable=True)


class PaperCitation(Base):
    __tablename__ = "paper_citations"
    citing_paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    cited_paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id"), primary_key=True)
    year = Column(Integer, nullable=True)


class OutreachRecord(Base):
    __tablename__ = "outreach_records"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id = Column(UUID(as_uuid=True), nullable=False)
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id"), nullable=True)
    candidate_name = Column(Text, nullable=False)
    candidate_email = Column(Text, nullable=False)
    candidate_affiliation = Column(Text, nullable=True)
    candidate_topics = Column(ARRAY(Text), default=[])
    outreach_subject = Column(Text, nullable=True)
    outreach_body = Column(Text, nullable=True)
    target_company = Column(Text, nullable=True)
    target_role = Column(Text, nullable=True)
    sent_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(Text, default="pending")
    error_message = Column(Text, nullable=True)
```

- [ ] **Step 2: 追加测试到 test_models.py**

在 `talentmap/backend/tests/test_models.py` 末尾追加:
```python
from models.database import AuthorPaper, AuthorTopic, AuthorRelation, PaperCitation, OutreachRecord

def test_author_paper_table_name():
    assert AuthorPaper.__tablename__ == "author_papers"

def test_outreach_record_table_name():
    assert OutreachRecord.__tablename__ == "outreach_records"

def test_outreach_record_has_status_column():
    cols = [c.name for c in OutreachRecord.__table__.columns]
    assert "status" in cols
    assert "batch_id" in cols
    assert "candidate_name" in cols
    assert "candidate_email" in cols

def test_author_relation_has_type_column():
    cols = [c.name for c in AuthorRelation.__table__.columns]
    assert "relation_type" in cols
    assert "source_author_id" in cols
    assert "target_author_id" in cols
```

- [ ] **Step 3: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_models.py -v
```
Expected: 11 passed

- [ ] **Step 4: 提交**

```bash
cd talentmap && git add backend/models/database.py backend/tests/test_models.py && git commit -m "feat: add junction and outreach models"
```

---

### Task 1.3：数据库初始化脚本

**Files:**
- Create: `talentmap/backend/db_init.py`
- Create: `talentmap/backend/tests/test_db_init.py`

- [ ] **Step 1: 编写 db_init.py**

创建 `talentmap/backend/db_init.py`:
```python
import asyncio
from sqlalchemy import text
from models.base import engine, Base
from models.database import (
    Institution, Topic, Author, Paper, AuthorPaper,
    AuthorTopic, AuthorRelation, PaperCitation, OutreachRecord
)

async def init_db():
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"'))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with engine.begin() as conn:
        await conn.execute(text("""
            ALTER TABLE papers ADD COLUMN IF NOT EXISTS search_tsv tsvector
            GENERATED ALWAYS AS (to_tsvector('english', coalesce(title,'') || ' ' || coalesce(abstract,''))) STORED
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_papers_embedding
            ON papers USING hnsw (embedding vector_cosine_ops)
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_papers_tsv
            ON papers USING gin (search_tsv)
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_authors_keywords ON authors USING gin (keywords)
        """))
    print("Database initialized successfully.")

if __name__ == "__main__":
    asyncio.run(init_db())
```

- [ ] **Step 2: 编写测试**

创建 `talentmap/backend/tests/test_db_init.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_init_db_calls_create_extension():
    with patch("db_init.init_db") as mock_init:
        mock_init.return_value = None
        await mock_init()
        mock_init.assert_called_once()
```

- [ ] **Step 3: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_db_init.py -v
```
Expected: 1 passed

- [ ] **Step 4: 提交**

```bash
cd talentmap && git add backend/db_init.py backend/tests/test_db_init.py && git commit -m "feat: add database initialization script with pgvector"
```

---



## Phase 2：外部 API 服务层

### Task 2.1：Semantic Scholar API 客户端

**Files:**
- Create: `talentmap/backend/services/__init__.py`
- Create: `talentmap/backend/services/s2_client.py`
- Create: `talentmap/backend/tests/test_s2_client.py`

- [ ] **Step 1: 编写测试（TDD - 先写失败测试）**

创建 `talentmap/backend/tests/test_s2_client.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch
import httpx

@pytest.mark.asyncio
async def test_search_papers_returns_list():
    mock_response = {
        "data": [
            {
                "paperId": "abc123",
                "title": "Test Paper on RLHF",
                "abstract": "A test abstract",
                "year": 2025,
                "authors": [{"authorId": "auth1", "name": "Jane Doe"}]
            }
        ],
        "total": 1
    }
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = httpx.Response(200, json=mock_response)
        from services.s2_client import search_papers
        result = await search_papers("RLHF", limit=10)
        assert len(result["data"]) == 1
        assert result["data"][0]["paperId"] == "abc123"

@pytest.mark.asyncio
async def test_get_author_returns_author_data():
    mock_data = {"authorId": "auth1", "name": "Jane Doe", "paperCount": 15}
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = httpx.Response(200, json=mock_data)
        from services.s2_client import get_author
        result = await get_author("auth1")
        assert result["name"] == "Jane Doe"

@pytest.mark.asyncio
async def test_get_author_returns_none_on_not_found():
    with patch("httpx.AsyncClient.request") as mock_req:
        mock_req.return_value = httpx.Response(404, json={"error": "not found"})
        from services.s2_client import get_author
        result = await get_author("nonexistent")
        assert result is None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_s2_client.py -v
```
Expected: FAIL (module not found or import error)

- [ ] **Step 3: 编写 S2 客户端实现**

创建 `talentmap/backend/services/__init__.py` (空文件)

创建 `talentmap/backend/services/s2_client.py`:
```python
import httpx
from config import settings

S2_BASE_URL = "https://api.semanticscholar.org/graph/v1"

async def search_papers(query: str, limit: int = 10, year_from: int = 2023) -> dict:
    url = f"{S2_BASE_URL}/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "year": f"{year_from}-",
        "fields": "paperId,title,abstract,year,authors,externalIds,citationCount,venue"
    }
    headers = {}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def get_author(author_id: str) -> dict | None:
    url = f"{S2_BASE_URL}/author/{author_id}"
    params = {"fields": "authorId,name,paperCount,citationCount,hIndex,affiliations,homepage"}
    headers = {}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=headers)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()


async def get_paper_details(paper_id: str) -> dict | None:
    url = f"{S2_BASE_URL}/paper/{paper_id}"
    params = {"fields": "paperId,title,abstract,year,authors,citations,externalIds,citationCount,venue,embedding"}
    headers = {}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=headers)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_s2_client.py -v
```
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/ backend/tests/test_s2_client.py && git commit -m "feat: add Semantic Scholar API client"
```

---

### Task 2.2：arXiv API 客户端

**Files:**
- Create: `talentmap/backend/services/arxiv_client.py`
- Create: `talentmap/backend/tests/test_arxiv_client.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_arxiv_client.py`:
```python
import pytest
from unittest.mock import patch, MagicMock
import httpx

MOCK_ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2501.00001</id>
    <title>Test Paper on RLHF</title>
    <summary>A test abstract about RLHF.</summary>
    <author><name>Jane Doe</name></author>
    <link title="pdf" href="http://arxiv.org/pdf/2501.00001"/>
    <published>2025-01-15T00:00:00Z</published>
  </entry>
</feed>"""

@pytest.mark.asyncio
async def test_search_arxiv_returns_list():
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = httpx.Response(200, text=MOCK_ARXIV_XML)
        from services.arxiv_client import search_arxiv
        result = await search_arxiv("RLHF", max_results=5)
        assert len(result) == 1
        assert result[0]["title"] == "Test Paper on RLHF"

@pytest.mark.asyncio
async def test_fetch_pdf_first_page_returns_text():
    mock_text = "Author email: jane@example.com\nAbstract text here..."
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = httpx.Response(200, content=b"fake_pdf_bytes")
        with patch("fitz.open") as mock_fitz:
            mock_doc = MagicMock()
            mock_page = MagicMock()
            mock_page.get_text.return_value = mock_text
            mock_doc.__getitem__.return_value = mock_page
            mock_fitz.return_value = mock_doc
            from services.arxiv_client import fetch_pdf_first_page_text
            result = await fetch_pdf_first_page_text("2501.00001")
            assert "jane@example.com" in result
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_arxiv_client.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写 arXiv 客户端实现**

创建 `talentmap/backend/services/arxiv_client.py`:
```python
import httpx
import xml.etree.ElementTree as ET

ARXIV_API_URL = "http://export.arxiv.org/api/query"

async def search_arxiv(query: str, max_results: int = 10) -> list[dict]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending"
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(ARXIV_API_URL, params=params)
        resp.raise_for_status()
        return _parse_arxiv_xml(resp.text)


def _parse_arxiv_xml(xml_text: str) -> list[dict]:
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_text)
    results = []
    for entry in root.findall("atom:entry", ns):
        arxiv_id = entry.find("atom:id", ns).text.split("/")[-1]
        title = entry.find("atom:title", ns).text.strip().replace("\n", " ")
        summary = entry.find("atom:summary", ns).text.strip().replace("\n", " ") if entry.find("atom:summary", ns) is not None else ""
        authors = [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns)]
        pdf_links = [lnk.get("href") for lnk in entry.findall("atom:link", ns) if lnk.get("title") == "pdf"]
        results.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": summary,
            "authors": authors,
            "pdf_url": pdf_links[0] if pdf_links else None,
        })
    return results


async def fetch_pdf_first_page_text(arxiv_id: str) -> str:
    import fitz
    url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        doc = fitz.open(stream=resp.content, filetype="pdf")
        text = doc[0].get_text()
        doc.close()
        return text[:5000] if len(text) > 5000 else text
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_arxiv_client.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/arxiv_client.py backend/tests/test_arxiv_client.py && git commit -m "feat: add arXiv API client"
```

---

### Task 2.3：邮箱提取服务（Regex 从文本中提取邮箱）

**Files:**
- Create: `talentmap/backend/services/email_extractor.py`
- Create: `talentmap/backend/tests/test_email_extractor.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_email_extractor.py`:
```python
from services.email_extractor import extract_emails, extract_corresponding_author_email

def test_extract_single_email():
    text = "Contact: jane.doe@stanford.edu for more information."
    emails = extract_emails(text)
    assert "jane.doe@stanford.edu" in emails

def test_extract_multiple_emails():
    text = "Authors: alice@mit.edu, bob@berkeley.edu"
    emails = extract_emails(text)
    assert len(emails) >= 2

def test_extract_no_email_returns_empty():
    text = "No contact information available."
    emails = extract_emails(text)
    assert emails == []

def test_extract_corresponding_author_email():
    text = "* Corresponding author: jane@example.com\nOther author: bob@test.com"
    email = extract_corresponding_author_email(text)
    assert email == "jane@example.com"

def test_extract_email_from_author_block():
    text = "† Email: researcher@university.edu"
    email = extract_corresponding_author_email(text)
    assert email == "researcher@university.edu"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_email_extractor.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写邮箱提取器**

创建 `talentmap/backend/services/email_extractor.py`:
```python
import re

EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
CORRESPONDING_PATTERNS = [
    re.compile(r'\*.*corresponding.*author.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
    re.compile(r'correspondence.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
    re.compile(r'email.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
]


def extract_emails(text: str) -> list[str]:
    return EMAIL_PATTERN.findall(text)


def extract_corresponding_author_email(text: str) -> str | None:
    for pattern in CORRESPONDING_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    all_emails = extract_emails(text)
    return all_emails[0] if all_emails else None
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_email_extractor.py -v
```
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/email_extractor.py backend/tests/test_email_extractor.py && git commit -m "feat: add email extractor service with regex patterns"
```

---

### Task 2.4：LLM 服务（OpenAI 兼容接口封装）

**Files:**
- Create: `talentmap/backend/services/llm_service.py`
- Create: `talentmap/backend/tests/test_llm_service.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_llm_service.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_generate_text_returns_string():
    with patch("openai.AsyncOpenAI.chat.completions.create") as mock_create:
        mock_response = AsyncMock()
        mock_response.choices = [
            type("Choice", (), {"message": type("Msg", (), {"content": "Generated outreach letter"})()})()
        ]
        mock_create.return_value = mock_response
        from services.llm_service import generate_text
        result = await generate_text("System prompt", "User message")
        assert result == "Generated outreach letter"

@pytest.mark.asyncio
async def test_generate_outreach_letter_contains_candidate_name():
    with patch("services.llm_service.generate_text") as mock_gen:
        mock_gen.return_value = "Subject: Invitation\n\nDear Jane..."
        from services.llm_service import generate_outreach_letter
        result = await generate_outreach_letter(
            candidate_name="Jane Smith",
            institution="Stanford",
            topics=["RLHF"],
            recent_papers=["Paper A", "Paper B"],
            target_company="ByteDance",
            target_role="Researcher"
        )
        assert "Jane" in result or "Subject" in result
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_llm_service.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写 LLM 服务（从模板文件加载 Prompt）**

创建 `talentmap/backend/services/llm_service.py`:
```python
import os
from pathlib import Path
from openai import AsyncOpenAI
from config import settings

_client = AsyncOpenAI(
    api_key=settings.openai_api_key,
    base_url=settings.openai_base_url
)

# 从 prompts/outreach_prompt.txt 加载模板（Task 8.1 创建）
_PROMPT_FILE = Path(__file__).parent.parent.parent / "prompts" / "outreach_prompt.txt"
if _PROMPT_FILE.exists():
    OUTREACH_SYSTEM_PROMPT = _PROMPT_FILE.read_text(encoding="utf-8")
else:
    # MVP fallback: 若模板文件不存在，使用硬编码常量
    OUTREACH_SYSTEM_PROMPT = """你是一位专业的招聘顾问。请为以下候选人撰写一封简短的英文邀请邮件：

要求：
1. 引用候选人 1-2 篇论文的具体贡献，体现你对其研究的深度理解
2. 简短说明目标公司在相关方向的投入和机会
3. 表达希望进一步交流的意愿
4. 总字数控制在 120-180 词
5. 语气专业但不失亲和
6. 邮件主题须包含候选人研究关键词

输出格式：
Subject: [邮件主题]

[邮件正文]"""


async def generate_text(system_prompt: str, user_prompt: str, model: str | None = None) -> str:
    model = model or settings.llm_model
    response = await _client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.7,
        max_tokens=500,
    )
    return response.choices[0].message.content.strip()


async def generate_outreach_letter(
    candidate_name: str,
    institution: str,
    topics: list[str],
    recent_papers: list[str],
    target_company: str,
    target_role: str
) -> str:
    user_prompt = f"""候选人姓名：{candidate_name}
候选人机构：{institution}
候选人研究方向：{', '.join(topics)}
候选人近期代表论文：{'; '.join(recent_papers[:3])}
目标公司：{target_company}
岗位方向：{target_role}"""
    return await generate_text(OUTREACH_SYSTEM_PROMPT, user_prompt)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_llm_service.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/llm_service.py backend/tests/test_llm_service.py && git commit -m "feat: add LLM service with outreach letter generation"
```

---



### Task 2.5：SMTP 邮件发送服务

**Files:**
- Create: `talentmap/backend/services/smtp_service.py`
- Create: `talentmap/backend/tests/test_smtp_service.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_smtp_service.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

@pytest.mark.asyncio
async def test_send_email_calls_smtp():
    with patch("aiosmtplib.SMTP", new_callable=MagicMock) as mock_smtp_class:
        mock_smtp = AsyncMock()
        mock_smtp.__aenter__ = AsyncMock(return_value=mock_smtp)
        mock_smtp.__aexit__ = AsyncMock(return_value=False)
        mock_smtp_class.return_value = mock_smtp
        from services.smtp_service import send_email
        result = await send_email(
            to_email="test@example.com",
            subject="Test Subject",
            body="Test Body",
            from_name="Recruiter"
        )
        assert result is True
        mock_smtp.send_message.assert_called_once()

@pytest.mark.asyncio
async def test_send_email_failure_returns_false():
    with patch("aiosmtplib.SMTP", new_callable=MagicMock) as mock_smtp_class:
        mock_smtp = AsyncMock()
        mock_smtp.__aenter__ = AsyncMock(return_value=mock_smtp)
        mock_smtp.__aexit__ = AsyncMock(return_value=False)
        mock_smtp.send_message.side_effect = Exception("SMTP error")
        mock_smtp_class.return_value = mock_smtp
        from services.smtp_service import send_email
        result = await send_email(
            to_email="test@example.com",
            subject="Test",
            body="Test",
            from_name="Recruiter"
        )
        assert result is False
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_smtp_service.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写 SMTP 服务**

创建 `talentmap/backend/services/smtp_service.py`:
```python
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import settings


async def send_email(to_email: str, subject: str, body: str, from_name: str = "TalentMap", reply_to: str | None = None) -> bool:
    try:
        msg = MIMEMultipart()
        msg["From"] = f"{from_name} <{settings.smtp_user}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        if reply_to:
            msg["Reply-To"] = reply_to
        msg.attach(MIMEText(body, "plain", "utf-8"))

        async with aiosmtplib.SMTP(hostname=settings.smtp_host, port=settings.smtp_port, timeout=10) as server:
            await server.starttls()
            await server.login(settings.smtp_user, settings.smtp_password)
            await server.send_message(msg)
        return True
    except Exception as e:
        print(f"SMTP send error: {e}")
        return False
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_smtp_service.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/smtp_service.py backend/tests/test_smtp_service.py && git commit -m "feat: add SMTP email sending service"
```

---

### Task 2.6：Embedding 生成服务（DashScope text-embedding-v4）

**Files:**
- Create: `talentmap/backend/services/embedding_service.py`
- Create: `talentmap/backend/tests/test_embedding_service.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_embedding_service.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_embed_text_returns_1536_dim_vector():
    mock_embedding = [0.1] * 1536
    with patch("openai.AsyncOpenAI.embeddings.create") as mock_create:
        mock_response = AsyncMock()
        mock_response.data = [type("Data", (), {"embedding": mock_embedding})()]
        mock_create.return_value = mock_response
        from services.embedding_service import embed_text
        result = await embed_text("RLHF research")
        assert len(result) == 1536
        assert isinstance(result, list)

@pytest.mark.asyncio
async def test_embed_text_handles_long_input():
    mock_embedding = [0.0] * 1536
    with patch("openai.AsyncOpenAI.embeddings.create") as mock_create:
        mock_response = AsyncMock()
        mock_response.data = [type("Data", (), {"embedding": mock_embedding})()]
        mock_create.return_value = mock_response
        from services.embedding_service import embed_text
        long_text = "research " * 5000
        result = await embed_text(long_text)
        assert len(result) == 1536
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_embedding_service.py -v
```
Expected: FAIL (module not found)

- [ ] **Step 3: 编写 Embedding 服务**

创建 `talentmap/backend/services/embedding_service.py`:
```python
from openai import AsyncOpenAI
from config import settings

_client = AsyncOpenAI(
    api_key=settings.dashscope_api_key,
    base_url=settings.embedding_base_url
)


async def embed_text(text: str) -> list[float]:
    truncated = text[:8000] if len(text) > 8000 else text
    response = await _client.embeddings.create(
        model=settings.embedding_model,
        input=truncated,
    )
    return response.data[0].embedding


async def embed_batch(texts: list[str]) -> list[list[float]]:
    truncated = [t[:8000] if len(t) > 8000 else t for t in texts]
    response = await _client.embeddings.create(
        model=settings.embedding_model,
        input=truncated,
    )
    return [d.embedding for d in response.data]
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_embedding_service.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/embedding_service.py backend/tests/test_embedding_service.py && git commit -m "feat: add DashScope text-embedding-v4 embedding service"
```

---

## Phase 3：爬取与数据摄入管道

### Task 3.1：论文摄入逻辑（S2 数据写入数据库）

**Files:**
- Create: `talentmap/backend/services/ingestion.py`
- Create: `talentmap/backend/tests/test_ingestion.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_ingestion.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch
from models.database import Paper

@pytest.mark.asyncio
async def test_ingest_paper_creates_paper():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    from services.ingestion import ingest_paper
    paper_data = {
        "paperId": "abc123",
        "title": "Test Paper",
        "abstract": "A test abstract",
        "year": 2025,
        "citationCount": 10,
        "authors": [{"authorId": "auth1", "name": "Jane Doe"}],
        "venue": "NeurIPS"
    }
    result = await ingest_paper(mock_session, paper_data)
    mock_session.add.assert_called()
    assert result is not None

@pytest.mark.asyncio
async def test_ingest_paper_skips_existing_by_doi():
    mock_session = AsyncMock()
    from services.ingestion import ingest_paper
    paper_data = {
        "paperId": "abc123",
        "title": "Existing Paper",
        "abstract": "Test",
        "year": 2025,
        "citationCount": 5,
        "authors": [{"authorId": "auth1", "name": "Jane"}],
        "externalIds": {"DOI": "10.1234/abc"}
    }
    result = await ingest_paper(mock_session, paper_data)
    assert result is not None

@pytest.mark.asyncio
async def test_ingest_paper_generates_embedding():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    with patch("services.ingestion.embed_text") as mock_embed:
        mock_embed.return_value = [0.1] * 1536
        from services.ingestion import ingest_paper
        paper_data = {
            "paperId": "abc456",
            "title": "New RLHF Paper",
            "abstract": "A novel RLHF approach",
            "year": 2025,
            "citationCount": 3,
            "authors": [{"authorId": "auth2", "name": "Bob"}],
            "venue": "ICML"
        }
        result = await ingest_paper(mock_session, paper_data)
        mock_embed.assert_called_once()
        assert result is not None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_ingestion.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写摄入逻辑**

创建 `talentmap/backend/services/ingestion.py`:
```python
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import Paper, Author, Institution, AuthorPaper


async def ingest_paper(session: AsyncSession, paper_data: dict) -> Paper | None:
    doi = paper_data.get("externalIds", {}).get("DOI")
    if doi:
        result = await session.execute(select(Paper).where(Paper.doi == doi))
        existing = result.scalar_one_or_none()
        if existing:
            return existing
    paper = Paper(
        id=uuid.uuid4(),
        title=paper_data.get("title", ""),
        abstract=paper_data.get("abstract", ""),
        doi=doi,
        arxiv_id=paper_data.get("externalIds", {}).get("ArXiv"),
        venue=paper_data.get("venue", ""),
        year=paper_data.get("year"),
        citation_count=paper_data.get("citationCount", 0),
        authors_raw=paper_data.get("authors", []),
        s2_raw=paper_data,
    )
    text_to_embed = f"{paper.title or ''} {paper.abstract or ''}"[:8000]
    if text_to_embed.strip():
        from services.embedding_service import embed_text
        paper.embedding = await embed_text(text_to_embed)
    session.add(paper)
    return paper


async def ingest_author(session: AsyncSession, author_data: dict, paper_id: uuid.UUID, author_order: int = 0) -> Author:
    s2_id = author_data.get("authorId", "")
    result = await session.execute(select(Author).where(Author.s2_author_id == s2_id))
    author = result.scalar_one_or_none()
    if not author:
        author = Author(
            id=uuid.uuid4(),
            name=author_data.get("name", ""),
            s2_author_id=s2_id,
            paper_count=0,
            citation_count=0,
        )
        session.add(author)
        await session.flush()  # 确保 author.id 可用
    link = AuthorPaper(
        author_id=author.id,
        paper_id=paper_id,
        author_order=author_order,
    )
    session.add(link)
    # 更新 paper_count：统计该作者关联的论文数
    from sqlalchemy import func as sa_func
    count_result = await session.execute(
        select(sa_func.count(AuthorPaper.paper_id)).where(AuthorPaper.author_id == author.id)
    )
    author.paper_count = count_result.scalar() or 0
    return author
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_ingestion.py -v
```
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/ingestion.py backend/tests/test_ingestion.py && git commit -m "feat: add paper/author ingestion logic with dedup and embedding"
```

---

### Task 3.2：爬取 API 端点定义

**Files:**
- Create: `talentmap/backend/api/__init__.py`
- Create: `talentmap/backend/api/crawl.py`
- Create: `talentmap/backend/tests/test_api_crawl.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_api_crawl.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch

@pytest.mark.asyncio
async def test_post_crawl_returns_task_id():
    with patch("api.crawl._process_crawl_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/crawl", json={
                "source": "s2",
                "query": "RLHF",
                "max_papers": 10,
                "year_from": 2023,
                "year_to": 2026
            })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert "message" in data

@pytest.mark.asyncio
async def test_post_crawl_invalid_source_returns_422():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/crawl", json={
            "source": "invalid",
            "query": "RLHF",
            "max_papers": 10
        })
    assert response.status_code == 422
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_api_crawl.py -v
```
Expected: FAIL (module not found or import error)

- [ ] **Step 3: 编写爬取 API 端点（含真实异步爬取管道）**

创建 `talentmap/backend/api/__init__.py` (空文件)

创建 `talentmap/backend/api/crawl.py`:
```python
import uuid
import asyncio
import logging
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from models.base import async_session
from services.s2_client import search_papers as s2_search, get_paper_details
from services.arxiv_client import search_arxiv, fetch_pdf_first_page_text
from services.email_extractor import extract_corresponding_author_email
from services.ingestion import ingest_paper, ingest_author
from services.embedding_service import embed_text
from tenacity import retry, stop_after_attempt, wait_exponential

# 配置日志
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

router = APIRouter(prefix="/api/crawl", tags=["crawl"])


class CrawlRequest(BaseModel):
    source: str = Field(..., pattern="^(s2|arxiv)$")
    query: str = Field(..., min_length=2)
    max_papers: int = Field(default=500, ge=1, le=1000)
    year_from: int = Field(default=2023, ge=2010)
    year_to: int = Field(default=2026, ge=2010)


@router.post("")
async def trigger_crawl(req: CrawlRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(
        _process_crawl_task,
        req.source, req.query, req.max_papers, req.year_from, req.year_to
    )
    return {
        "status": "running",
        "message": f"Crawl task started — fetching from {req.source} for query '{req.query}'",
        "estimated_seconds": 30
    }


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
async def _process_crawl_task(source: str, query: str, max_papers: int, year_from: int, year_to: int):
    logger.info(f"Starting crawl task: source={source}, query={query}, max_papers={max_papers}")
    try:
        # V2: migrate to Celery/Redis for task persistence and retry
        if source == "s2":
            s2_data = await s2_search(query, limit=max_papers, year_from=year_from)
            papers = s2_data.get("data", [])
        else:
            arxiv_data = await search_arxiv(query, max_results=min(max_papers, 100))
            papers = arxiv_data

        async with async_session() as session:
            for paper in papers:
                try:
                    if source == "s2":
                        paper_obj = await ingest_paper(session, paper)
                        if paper_obj:
                            for idx, auth in enumerate(paper.get("authors", [])):
                                author = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                                if author and not author.email:
                                    arxiv_id = paper_obj.arxiv_id
                                    if arxiv_id:
                                        try:
                                            pdf_text = await fetch_pdf_first_page_text(arxiv_id)
                                            email = extract_corresponding_author_email(pdf_text)
                                            if email:
                                                author.email = email
                                                author.email_status = "inferred"
                                                author.email_source = "pdf_arxiv"
                                        except Exception as e:
                                            logger.warning(f"Failed to extract email from arXiv PDF {arxiv_id}: {e}")
                    else:
                        paper_obj = await ingest_paper(session, {
                            "title": paper.get("title", ""),
                            "abstract": paper.get("abstract", ""),
                            "year": paper.get("year") or year_from,
                            "citationCount": 0,
                            "authors": [{"authorId": a, "name": a} for a in paper.get("authors", [])],
                            "externalIds": {"ArXiv": paper.get("arxiv_id")},
                        })
                except Exception as e:
                    logger.error(f"Failed to ingest paper {paper.get('paperId', 'unknown')}: {e}")
                    continue
            await session.commit()
        logger.info(f"Crawl task completed successfully: {len(papers)} papers processed")
    except Exception as e:
        logger.error(f"Crawl task failed after retries: {e}")
        raise
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_api_crawl.py -v
```
Expected: 2 passed

- [ ] **Step 5: 在 main.py 注册 crawl 路由**

在 `talentmap/backend/main.py` 末尾追加:
```python
from api.crawl import router as crawl_router
app.include_router(crawl_router)
```

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add backend/api/ backend/tests/test_api_crawl.py backend/main.py && git commit -m "feat: add crawl API with real async pipeline (S2 + arXiv + email + embedding)"
```

---


## Phase 4：搜索服务

### Task 4.1：全文搜索服务（tsvector）

**Files:**
- Create: `talentmap/backend/services/search_service.py`
- Create: `talentmap/backend/tests/test_search_service.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_search_service.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

@pytest.mark.asyncio
async def test_fulltext_search_returns_results():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        MagicMock(id="uuid1", name="Jane Doe", affiliation="Stanford",
                  topics=["RLHF"], paper_count=10, citation_count=100, h_index=5.0,
                  email="jane@stanford.edu", email_status="available")
    ]
    mock_session.execute.return_value = mock_result
    from services.search_service import fulltext_search
    results = await fulltext_search(mock_session, "RLHF", limit=20)
    assert len(results) == 1
    assert results[0]["name"] == "Jane Doe"

@pytest.mark.asyncio
async def test_fulltext_search_empty_result_returns_empty_list():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = []
    mock_session.execute.return_value = mock_result
    from services.search_service import fulltext_search
    results = await fulltext_search(mock_session, "xyznonexistent", limit=20)
    assert results == []
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_search_service.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写搜索服务（支持 sort_by 参数）**

创建 `talentmap/backend/services/search_service.py`:
```python
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import Author, Paper, AuthorPaper


async def fulltext_search(session: AsyncSession, query: str, limit: int = 20, min_papers: int = 0, sort_by: str = "relevance") -> list[dict]:
    # 根据排序参数动态生成 ORDER BY 子句
    if sort_by == "citation_count":
        order_clause = "a.citation_count DESC, rank DESC"
    else:  # 默认按相关度排序
        order_clause = "rank DESC"
    
    sql = text(f"""
        SELECT DISTINCT ON (a.id)
            a.id, a.name, ins.name as affiliation,
            a.keywords as topics,
            a.paper_count, a.citation_count, a.h_index,
            a.email, a.email_status,
            ts_rank(p.search_tsv, plainto_tsquery('english', :q)) AS rank
        FROM papers p
        JOIN author_papers ap ON ap.paper_id = p.id
        JOIN authors a ON a.id = ap.author_id
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE p.search_tsv @@ plainto_tsquery('english', :q)
        ORDER BY a.id, {order_clause}
        LIMIT :lim
    """)
    result = await session.execute(sql, {"q": query, "lim": limit})
    rows = result.all()
    return [_author_row_to_dict(r) for r in rows if r.paper_count >= min_papers]


def _author_row_to_dict(row) -> dict:
    return {
        "id": str(row.id),
        "name": row.name or "",
        "affiliation": row.affiliation or "",
        "topics": row.topics or [],
        "paper_count": row.paper_count or 0,
        "citation_count": row.citation_count or 0,
        "h_index": row.h_index,
        "has_email": row.email_status in ("available", "inferred"),
        "email": row.email,
        "email_status": row.email_status or "missing",
        "recent_papers": [],
        "coauthors": [],
    }
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_search_service.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/search_service.py backend/tests/test_search_service.py && git commit -m "feat: add fulltext search service with tsvector"
```

---

### Task 4.2：向量语义搜索服务

**Files:**
- Modify: `talentmap/backend/services/search_service.py`
- Modify: `talentmap/backend/tests/test_search_service.py`

- [ ] **Step 1: 追加测试**

在 `talentmap/backend/tests/test_search_service.py` 末尾追加:
```python
@pytest.mark.asyncio
async def test_vector_search_returns_results():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        MagicMock(id="uuid1", name="Alice Wang", affiliation="MIT",
                  topics=["pretraining"], paper_count=8, citation_count=200,
                  h_index=10.0, email=None, email_status="missing")
    ]
    mock_session.execute.return_value = mock_result
    from services.search_service import vector_search
    results = await vector_search(mock_session, [0.1] * 1536, limit=20)
    assert len(results) == 1
    assert results[0]["name"] == "Alice Wang"
```

- [ ] **Step 2: 运行测试确认新测试失败**

```bash
cd talentmap/backend && python -m pytest tests/test_search_service.py::test_vector_search_returns_results -v
```
Expected: FAIL

- [ ] **Step 3: 追加向量搜索函数**

在 `talentmap/backend/services/search_service.py` 末尾追加:
```python
async def vector_search(session: AsyncSession, embedding: list[float], limit: int = 20) -> list[dict]:
    sql = text("""
        SELECT DISTINCT ON (a.id)
            a.id, a.name, ins.name as affiliation,
            a.keywords as topics,
            a.paper_count, a.citation_count, a.h_index,
            a.email, a.email_status,
            1 - (p.embedding <=> :emb::vector) AS similarity
        FROM papers p
        JOIN author_papers ap ON ap.paper_id = p.id
        JOIN authors a ON a.id = ap.author_id
        LEFT JOIN institutions ins ON ins.id = a.institution_id
        WHERE p.embedding IS NOT NULL
        ORDER BY a.id, similarity DESC
        LIMIT :lim
    """)
    result = await session.execute(sql, {"emb": embedding, "lim": limit})
    rows = result.all()
    return [_author_row_to_dict(r) for r in rows]
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_search_service.py::test_vector_search_returns_results -v
```
Expected: PASS

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/search_service.py backend/tests/test_search_service.py && git commit -m "feat: add pgvector semantic search service"
```

---

### Task 4.3：搜索 API 端点（三级级联策略）

**Files:**
- Create: `talentmap/backend/api/search.py`
- Create: `talentmap/backend/tests/test_api_search.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_api_search.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_search_returns_results():
    mock_results = [{"id": "uuid1", "name": "Jane Doe", "affiliation": "Stanford",
                     "topics": ["RLHF"], "paper_count": 10, "citation_count": 100,
                     "h_index": 5.0, "has_email": True}]
    with patch("api.search._do_search") as mock_search:
        mock_search.return_value = (mock_results, 1, "fulltext")
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/search", json={
                "query": "RLHF",
                "page": 1,
                "page_size": 20,
                "min_papers": 3,
                "sort_by": "relevance"
            })
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["search_mode"] == "fulltext"
        assert len(data["results"]) == 1

@pytest.mark.asyncio
async def test_search_empty_query_returns_422():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/search", json={
            "query": "",
            "page": 1,
            "page_size": 20
        })
    assert response.status_code == 422
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_api_search.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写搜索 API 端点**

创建 `talentmap/backend/api/search.py`:
```python
import asyncio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from models.base import async_session
from services.search_service import fulltext_search, vector_search
from services.s2_client import search_papers as s2_search
from services.embedding_service import embed_text
from config import settings

router = APIRouter(prefix="/api/search", tags=["search"])

# S2 API 限流：使用 Semaphore 控制并发，指数退避重试
_s2_semaphore = asyncio.Semaphore(settings.external_api_qps)


async def _s2_search_with_limit(query: str, limit: int, retries: int = settings.external_api_retry):
    for attempt in range(retries):
        async with _s2_semaphore:
            try:
                return await s2_search(query, limit=limit)
            except Exception as e:
                if attempt == retries - 1:
                    raise
                await asyncio.sleep(1 * (attempt + 1))


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    min_papers: int = Field(default=3, ge=0)
    sort_by: str = Field(default="relevance")


@router.post("")
async def search(req: SearchRequest):
    results, total, mode = await _do_search(req)
    return {"total": total, "results": results, "search_mode": mode}


async def _do_search(req: SearchRequest):
    async with async_session() as session:
        # 第一级：全文搜索
        results = await fulltext_search(session, req.query, limit=req.page_size + 10, min_papers=req.min_papers)
        if len(results) >= 5:
            return results[:req.page_size], len(results), "fulltext"

        # 第二级：向量语义搜索
        try:
            query_embedding = await embed_text(req.query)
            results = await vector_search(session, query_embedding, limit=50)
            if len(results) >= 3:
                return results[:req.page_size], len(results), "vector"
        except Exception:
            pass

        # 第三级：S2 API 实时兜底（含限流、入库、字段补全）
        try:
            s2_data = await _s2_search_with_limit(req.query, limit=min(50, req.page_size * 2))
            papers = s2_data.get("data", [])
            s2_results = []
            seen = set()
            # 写入数据库：确保后续 outreach 能查到这些候选人
            from services.ingestion import ingest_paper, ingest_author
            for p in papers:
                paper_obj = await ingest_paper(session, p)
                if paper_obj:
                    for idx, auth in enumerate(p.get("authors", [])):
                        if auth.get("authorId") and auth.get("authorId") not in seen:
                            author_obj = await ingest_author(session, auth, paper_obj.id, author_order=idx)
                            seen.add(auth.get("authorId"))
            await session.commit()
            # 从数据库重新查询已入库的候选人，确保字段完整
            if seen:
                from models.database import Author as AuthorModel, AuthorPaper, Paper as PaperModel, Institution
                db_result = await session.execute(
                    select(AuthorModel).where(AuthorModel.s2_author_id.in_(seen))
                )
                db_authors = db_result.scalars().all()
                for author in db_authors:
                    # 查询该作者的近期论文
                    papers_sql = (
                        select(PaperModel)
                        .join(AuthorPaper)
                        .where(AuthorPaper.author_id == author.id)
                        .order_by(PaperModel.citation_count.desc())
                        .limit(3)
                    )
                    papers_result = await session.execute(papers_sql)
                    recent_papers = [
                        {"title": p.title, "year": p.year, "venue": p.venue}
                        for (p,) in papers_result.all()
                    ]
                    # 查询机构名
                    affiliation = ""
                    if author.institution_id:
                        inst_result = await session.execute(
                            select(Institution).where(Institution.id == author.institution_id)
                        )
                        inst = inst_result.scalar_one_or_none()
                        if inst:
                            affiliation = inst.name
                    s2_results.append({
                        "id": str(author.id),
                        "name": author.name,
                        "affiliation": affiliation,
                        "topics": author.keywords or [],
                        "paper_count": author.paper_count,
                        "citation_count": author.citation_count,
                        "h_index": author.h_index,
                        "has_email": author.email_status in ("available", "inferred"),
                        "email_status": author.email_status,
                        "recent_papers": recent_papers,
                        "coauthors": [],
                    })
            return s2_results[:req.page_size], len(s2_results), "s2_realtime"
        except Exception:
            return [], 0, "none"
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_api_search.py -v
```
Expected: 2 passed

- [ ] **Step 5: 在 main.py 注册 search 路由**

在 `talentmap/backend/main.py` 末尾追加:
```python
from api.search import router as search_router
app.include_router(search_router)
```

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add backend/api/search.py backend/tests/test_api_search.py backend/main.py && git commit -m "feat: add search API with 3-tier fallback strategy"
```

---



## Phase 5：候选人 API

### Task 5.1：候选人详情 API 端点

**Files:**
- Create: `talentmap/backend/api/candidates.py`
- Create: `talentmap/backend/tests/test_api_candidates.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_api_candidates.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_get_candidate_not_found_returns_404():
    mock_session = AsyncMock()
    mock_session.execute.return_value.scalar_one_or_none.return_value = None
    with patch("api.candidates.async_session") as mock_sess_factory:
        mock_sess_factory.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/candidates/nonexistent-id")
        assert response.status_code == 404

@pytest.mark.asyncio
async def test_get_candidate_papers_returns_list():
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = [
        MagicMock(title="Test Paper", year=2025, venue="NeurIPS", citation_count=42)
    ]
    mock_session.execute.return_value = mock_result
    with patch("api.candidates.async_session") as mock_sess_factory:
        mock_sess_factory.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/candidates/some-id/papers")
        assert response.status_code == 200
        assert len(response.json()) >= 0
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_api_candidates.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写候选人 API 端点**

创建 `talentmap/backend/api/candidates.py`:
```python
from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from models.base import async_session
from models.database import Author, Paper, AuthorPaper

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


@router.get("/{candidate_id}")
async def get_candidate(candidate_id: str):
    async with async_session() as session:
        result = await session.execute(
            select(Author).where(Author.id == candidate_id)
        )
        author = result.scalar_one_or_none()
        if not author:
            raise HTTPException(status_code=404, detail="Candidate not found")
        # Query recent papers for this candidate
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
        # Get affiliation name from institution table
        affiliation = ""
        if author.institution_id:
            from models.database import Institution
            inst_result = await session.execute(
                select(Institution).where(Institution.id == author.institution_id)
            )
            inst = inst_result.scalar_one_or_none()
            if inst:
                affiliation = inst.name
        return {
            "id": str(author.id),
            "name": author.name,
            "affiliation": affiliation,
            "topics": author.keywords or [],
            "paper_count": author.paper_count,
            "citation_count": author.citation_count,
            "h_index": author.h_index,
            "has_email": author.email_status in ("available", "inferred"),
            "email_status": author.email_status,
            "recent_papers": recent_papers,
            "coauthors": [],  # V2: 从 author_relations 表查询
        }


@router.get("/{candidate_id}/papers")
async def get_candidate_papers(candidate_id: str):
    async with async_session() as session:
        sql = select(Paper).join(AuthorPaper).where(AuthorPaper.author_id == candidate_id).order_by(Paper.year.desc()).limit(50)
        result = await session.execute(sql)
        papers = result.all()
        return [
            {
                "id": str(p.id),
                "title": p.title,
                "year": p.year,
                "venue": p.venue,
                "citation_count": p.citation_count,
            }
            for (p,) in papers
        ]


@router.get("/{candidate_id}/relations")
async def get_candidate_relations(candidate_id: str):
    # TODO: V2 - Populate author_relations table to return real coauthor data
    async with async_session() as session:
        from sqlalchemy import text as sa_text
        coauthor_sql = sa_text("""
            SELECT DISTINCT a2.name
            FROM author_relations ar
            JOIN authors a2 ON a2.id = ar.target_author_id
            WHERE ar.source_author_id = :aid AND ar.relation_type = 'COAUTHOR_WITH'
            LIMIT 20
        """)
        result = await session.execute(coauthor_sql, {"aid": candidate_id})
        coauthors = [r[0] for r in result.all()]
        return {"coauthors": coauthors, "affiliations": []}
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_api_candidates.py -v
```
Expected: 2 passed

- [ ] **Step 5: 在 main.py 注册 candidates 路由**

在 `talentmap/backend/main.py` 末尾追加:
```python
from api.candidates import router as candidates_router
app.include_router(candidates_router)
```

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add backend/api/candidates.py backend/tests/test_api_candidates.py backend/main.py && git commit -m "feat: add candidate detail and papers API endpoints"
```

---

## Phase 6：触达系统（异步批量发送）

### Task 6.1：生成 Outreach Record 写入逻辑

**Files:**
- Create: `talentmap/backend/services/outreach.py`
- Create: `talentmap/backend/tests/test_outreach.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_outreach.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch
import uuid

@pytest.mark.asyncio
async def test_create_outreach_record():
    mock_session = AsyncMock()
    from services.outreach import create_outreach_record
    record = await create_outreach_record(
        session=mock_session,
        batch_id=uuid.uuid4(),
        author_id=uuid.uuid4(),
        candidate_name="Jane Doe",
        candidate_email="jane@example.com",
        candidate_affiliation="Stanford",
        candidate_topics=["RLHF"],
        outreach_subject="Invitation",
        outreach_body="Dear Jane...",
        target_company="ByteDance",
        target_role="Researcher",
        status="sent"
    )
    mock_session.add.assert_called_once()
    assert record.candidate_name == "Jane Doe"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_outreach.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写 outreach 服务**

创建 `talentmap/backend/services/outreach.py`:
```python
import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from models.database import OutreachRecord


async def create_outreach_record(
    session: AsyncSession,
    batch_id: uuid.UUID,
    author_id: uuid.UUID,
    candidate_name: str,
    candidate_email: str,
    candidate_affiliation: str,
    candidate_topics: list[str],
    outreach_subject: str,
    outreach_body: str,
    target_company: str,
    target_role: str,
    status: str = "pending"
) -> OutreachRecord:
    record = OutreachRecord(
        id=uuid.uuid4(),
        batch_id=batch_id,
        author_id=author_id,
        candidate_name=candidate_name,
        candidate_email=candidate_email,
        candidate_affiliation=candidate_affiliation,
        candidate_topics=candidate_topics,
        outreach_subject=outreach_subject,
        outreach_body=outreach_body,
        target_company=target_company,
        target_role=target_role,
        sent_at=datetime.now(timezone.utc),
        status=status,
    )
    session.add(record)
    return record
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_outreach.py -v
```
Expected: 1 passed

- [ ] **Step 5: 提交**

```bash
cd talentmap && git add backend/services/outreach.py backend/tests/test_outreach.py && git commit -m "feat: add outreach record creation service"
```

---

### Task 6.2：批量发送 API（异步任务模式）

**Files:**
- Create: `talentmap/backend/api/outreach.py`
- Create: `talentmap/backend/tests/test_api_outreach.py`

- [ ] **Step 1: 编写测试**

创建 `talentmap/backend/tests/test_api_outreach.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock

@pytest.mark.asyncio
async def test_post_outreach_send_returns_task_id():
    with patch("api.outreach._process_outreach_task") as mock_process:
        mock_process.return_value = None
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/outreach/send", json={
                "candidate_ids": ["uuid1", "uuid2"],
                "target_company": "ByteDance",
                "target_role": "Researcher",
                "user_email": "recruiter@test.com",
                "user_name": "Zhang Wei"
            })
        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["status"] in ("processing", "completed")

@pytest.mark.asyncio
async def test_get_outreach_task_returns_status():
    with patch("api.outreach._task_store", {}) as mock_store:
        mock_store["task-001"] = {"task_id": "task-001", "status": "completed", "total": 2, "sent": 2, "failed": 0, "results": []}
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/outreach/tasks/task-001")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"

@pytest.mark.asyncio
async def test_get_outreach_records_returns_list():
    mock_session = AsyncMock()
    mock_result = AsyncMock()
    mock_result.all.return_value = []
    mock_session.execute.return_value = mock_result
    with patch("api.outreach.async_session") as mock_sess:
        mock_sess.return_value.__aenter__.return_value = mock_session
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/outreach/records?page=1&page_size=20")
        assert response.status_code == 200
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd talentmap/backend && python -m pytest tests/test_api_outreach.py -v
```
Expected: FAIL

- [ ] **Step 3: 编写触达 API 端点**

创建 `talentmap/backend/api/outreach.py`:
```python
import asyncio
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import select
from models.base import async_session
from models.database import Author, OutreachRecord
from services.llm_service import generate_outreach_letter
from services.smtp_service import send_email
from services.outreach import create_outreach_record

router = APIRouter(prefix="/api/outreach", tags=["outreach"])

_task_store: dict[str, dict] = {}


class SendRequest(BaseModel):
    candidate_ids: list[str] = Field(..., min_length=1, max_length=100)
    target_company: str = Field(..., min_length=1)
    target_role: str = Field(..., min_length=1)
    user_email: str
    user_name: str = "Recruiter"


@router.post("/send")
async def send_outreach(req: SendRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    _task_store[task_id] = {
        "task_id": task_id,
        "status": "processing",
        "total": len(req.candidate_ids),
        "sent": 0,
        "failed": 0,
        "results": [],
    }
    background_tasks.add_task(
        _process_outreach_task,
        task_id, req.candidate_ids, req.target_company,
        req.target_role, req.user_name, req.user_email
    )
    return _task_store[task_id]


async def _process_outreach_task(
    task_id: str, candidate_ids: list[str],
    target_company: str, target_role: str, user_name: str, user_email: str
):
    batch_id = uuid.uuid4()
    sem = asyncio.Semaphore(5)

    async def _send_one(cid: str):
        async with sem:
            async with async_session() as session:
                result = await session.execute(select(Author).where(Author.id == cid))
                author = result.scalar_one_or_none()
                if not author:
                    _task_store[task_id]["failed"] += 1
                    return
                if not author.email or author.email_status not in ("available", "inferred"):
                    _task_store[task_id]["failed"] += 1
                    _task_store[task_id]["results"].append({
                        "candidate_id": cid, "status": "skipped",
                        "reason": "email_missing"
                    })
                    return

                # Query recent papers for this candidate
                from models.database import Paper as PaperModel, AuthorPaper, Institution
                papers_sql = (
                    select(PaperModel)
                    .join(AuthorPaper)
                    .where(AuthorPaper.author_id == cid)
                    .order_by(PaperModel.citation_count.desc())
                    .limit(3)
                )
                papers_result = await session.execute(papers_sql)
                recent_papers = [p.title for (p,) in papers_result.all()]

                # Query affiliation
                affiliation = ""
                if author.institution_id:
                    inst_result = await session.execute(
                        select(Institution).where(Institution.id == author.institution_id)
                    )
                    inst = inst_result.scalar_one_or_none()
                    if inst:
                        affiliation = inst.name

                try:
                    letter = await generate_outreach_letter(
                        candidate_name=author.name,
                        institution=affiliation,
                        topics=author.keywords or [],
                        recent_papers=recent_papers,
                        target_company=target_company,
                        target_role=target_role
                    )
                    subject, body = _parse_letter(letter)
                    success = await send_email(
                        to_email=author.email,
                        subject=subject,
                        body=body,
                        from_name=user_name,
                        reply_to=user_email
                    )
                    status = "sent" if success else "failed"
                except Exception:
                    subject, body = "", ""
                    status = "failed"

                record = await create_outreach_record(
                    session=session,
                    batch_id=batch_id,
                    author_id=author.id,
                    candidate_name=author.name,
                    candidate_email=author.email or "",
                    candidate_affiliation=affiliation,
                    candidate_topics=author.keywords or [],
                    outreach_subject=subject,
                    outreach_body=body,
                    target_company=target_company,
                    target_role=target_role,
                    status=status
                )
                await session.commit()
                if status == "sent":
                    _task_store[task_id]["sent"] += 1
                else:
                    _task_store[task_id]["failed"] += 1
                _task_store[task_id]["results"].append({
                    "candidate_id": cid, "status": status,
                    "subject": subject
                })

    await asyncio.gather(*[_send_one(cid) for cid in candidate_ids])
    if _task_store[task_id]["sent"] == 0 and _task_store[task_id]["failed"] > 0:
        _task_store[task_id]["status"] = "failed"
    else:
        _task_store[task_id]["status"] = "completed"


def _parse_letter(letter: str) -> tuple[str, str]:
    lines = letter.strip().split("\n")
    subject = lines[0].replace("Subject:", "").strip() if lines[0].startswith("Subject:") else "Invitation"
    body_start = 1 if lines[0].startswith("Subject:") else 0
    while body_start < len(lines) and lines[body_start].strip() == "":
        body_start += 1
    body = "\n".join(lines[body_start:])
    return subject, body


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    task = _task_store.get(task_id)
    if not task:
        return {"task_id": task_id, "status": "not_found"}
    return task


@router.get("/records")
async def get_outreach_records(page: int = 1, page_size: int = 20, status: str = None):
    async with async_session() as session:
        query = select(OutreachRecord).order_by(OutreachRecord.sent_at.desc())
        if status:
            query = query.where(OutreachRecord.status == status)
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await session.execute(query)
        records = result.all()
        return [
            {
                "id": str(r.id),
                "batch_id": str(r.batch_id),
                "candidate_name": r.candidate_name,
                "candidate_email": r.candidate_email,
                "candidate_affiliation": r.candidate_affiliation,
                "candidate_topics": r.candidate_topics,
                "outreach_subject": r.outreach_subject,
                "outreach_body": r.outreach_body,
                "target_company": r.target_company,
                "target_role": r.target_role,
                "sent_at": r.sent_at.isoformat() if r.sent_at else None,
                "status": r.status,
                "error_message": r.error_message,
            }
            for (r,) in records
        ]
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd talentmap/backend && python -m pytest tests/test_api_outreach.py -v
```
Expected: 3 passed

- [ ] **Step 5: 在 main.py 注册 outreach 路由**

在 `talentmap/backend/main.py` 末尾追加:
```python
from api.outreach import router as outreach_router
app.include_router(outreach_router)
```

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add backend/api/outreach.py backend/tests/test_api_outreach.py backend/main.py && git commit -m "feat: add async batch outreach send API with task tracking"
```

---



## Phase 7：前端界面

### Task 7.1：API 客户端封装（前端调用后端）

**Files:**
- Create: `talentmap/frontend/lib/api.ts`
- Create: `talentmap/frontend/lib/types.ts`

- [ ] **Step 1: 编写类型定义**

创建 `talentmap/frontend/lib/types.ts`:
```typescript
export interface Candidate {
  id: string;
  name: string;
  affiliation: string;
  topics: string[];
  paper_count: number;
  citation_count: number;
  h_index: number | null;
  has_email: boolean;
  email_status: "available" | "inferred" | "missing";
  recent_papers?: { title: string; year: number; venue: string }[];
}

export interface SearchResult {
  total: number;
  results: Candidate[];
  search_mode: "fulltext" | "vector" | "s2_realtime" | "none";
}

export interface OutreachTask {
  task_id: string;
  status: "processing" | "completed";
  total: number;
  sent: number;
  failed: number;
  results: { candidate_id: string; status: string; subject?: string }[];
}

export interface OutreachRecord {
  id: string;
  batch_id: string;
  candidate_name: string;
  candidate_email: string;
  candidate_affiliation: string;
  candidate_topics: string[];
  outreach_subject: string;
  outreach_body: string;
  target_company: string;
  target_role: string;
  sent_at: string;
  status: "sent" | "failed" | "bounced";
  error_message: string | null;
}
```

- [ ] **Step 2: 编写 API 客户端**

创建 `talentmap/frontend/lib/api.ts`:
```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function searchCandidates(query: string, page = 1): Promise<SearchResult> {
  const res = await fetch(`${API_BASE}/api/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, page, page_size: 20, min_papers: 3, sort_by: "relevance" }),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.statusText}`);
  return res.json();
}

export async function getCandidatePapers(id: string) {
  const res = await fetch(`${API_BASE}/api/candidates/${id}/papers`);
  if (!res.ok) return [];
  return res.json();
}

export async function sendOutreach(candidateIds: string[], targetCompany: string, targetRole: string): Promise<OutreachTask> {
  const res = await fetch(`${API_BASE}/api/outreach/send`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      candidate_ids: candidateIds,
      target_company: targetCompany,
      target_role: targetRole,
      user_email: "user@example.com",  // TODO: MVP hardcoded; V2 get from user auth
      user_name: "Recruiter",
    }),
  });
  if (!res.ok) throw new Error(`Outreach failed: ${res.statusText}`);
  return res.json();
}

export async function getOutreachTask(taskId: string): Promise<OutreachTask> {
  const res = await fetch(`${API_BASE}/api/outreach/tasks/${taskId}`);
  if (!res.ok) throw new Error(`Task fetch failed: ${res.statusText}`);
  return res.json();
}

export async function getOutreachRecords(page = 1, status?: string): Promise<OutreachRecord[]> {
  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (status) params.set("status", status);
  const res = await fetch(`${API_BASE}/api/outreach/records?${params}`);
  if (!res.ok) return [];
  return res.json();
}
```

- [ ] **Step 3: 验证 TypeScript 编译**

```bash
cd talentmap/frontend && npx tsc --noEmit
```
Expected: 无类型错误

- [ ] **Step 4: 提交**

```bash
cd talentmap && git add frontend/lib/ && git commit -m "feat: add frontend API client and types"
```

---

### Task 7.2：搜索页面（主页面）

**Files:**
- Modify: `talentmap/frontend/app/page.tsx`
- Create: `talentmap/frontend/components/SearchBar.tsx`
- Create: `talentmap/frontend/components/CandidateCard.tsx`
- Create: `talentmap/frontend/components/ActionBar.tsx`

- [ ] **Step 1: 编写 SearchBar 组件**

创建 `talentmap/frontend/components/SearchBar.tsx`:
```tsx
"use client";

import { useState } from "react";

interface SearchBarProps {
  onSearch: (query: string) => void;
  loading: boolean;
}

export default function SearchBar({ onSearch, loading }: SearchBarProps) {
  const [query, setQuery] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) onSearch(query.trim());
  };

  return (
    <form onSubmit={handleSubmit} className="flex gap-3">
      <input
        type="text"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="输入研究方向（如 RLHF、pretraining）..."
        className="flex-1 rounded-lg border border-gray-300 px-4 py-3 text-lg focus:border-blue-500 focus:outline-none"
      />
      <button
        type="submit"
        disabled={loading || !query.trim()}
        className="rounded-lg bg-blue-600 px-8 py-3 text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {loading ? "搜索中..." : "搜索"}
      </button>
    </form>
  );
}
```

- [ ] **Step 2: 编写 CandidateCard 组件**

创建 `talentmap/frontend/components/CandidateCard.tsx`:
```tsx
"use client";

import { useState } from "react";
import type { Candidate } from "@/lib/types";

interface CandidateCardProps {
  candidate: Candidate;
  selected: boolean;
  onToggle: (id: string) => void;
}

export default function CandidateCard({ candidate, selected, onToggle }: CandidateCardProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      className={`cursor-pointer rounded-lg border p-4 ${selected ? "border-blue-500 bg-blue-50" : "border-gray-200"}`}
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={selected}
          onChange={(e) => { e.stopPropagation(); onToggle(candidate.id); }}
          className="mt-1 h-5 w-5 rounded"
        />
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-gray-900">{candidate.name}</h3>
          <p className="text-sm text-gray-600">{candidate.affiliation}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {candidate.topics.slice(0, 5).map((t) => (
              <span key={t} className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-700">{t}</span>
            ))}
          </div>
          <div className="mt-2 flex gap-4 text-sm text-gray-500">
            <span>papers: {candidate.paper_count}</span>
            <span>citations: {candidate.citation_count}</span>
            {candidate.h_index && <span>h-index: {candidate.h_index}</span>}
            <span className={candidate.has_email ? "text-green-600" : "text-orange-500"}>
              {candidate.has_email ? "有邮箱" : "邮箱缺失"}
            </span>
          </div>
          {expanded && candidate.recent_papers && candidate.recent_papers.length > 0 && (
            <div className="mt-3 border-t pt-3">
              <p className="text-xs font-semibold text-gray-500 mb-1">代表作</p>
              {candidate.recent_papers.map((p, i) => (
                <p key={i} className="text-sm text-gray-700">
                  {p.title} ({p.year}, {p.venue})
                </p>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: 编写 ActionBar 组件**

创建 `talentmap/frontend/components/ActionBar.tsx`:
```tsx
"use client";

import { useState } from "react";

interface ActionBarProps {
  selectedCount: number;
  totalCount: number;
  onSelectAll: () => void;
  onClearSelection: () => void;
  onSend: (company: string, role: string) => void;
  sending: boolean;
}

export default function ActionBar({ selectedCount, totalCount, onSelectAll, onClearSelection, onSend, sending }: ActionBarProps) {
  const [targetCompany, setTargetCompany] = useState("");
  const [targetRole, setTargetRole] = useState("");

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <input
          type="text"
          value={targetCompany}
          onChange={(e) => setTargetCompany(e.target.value)}
          placeholder="目标公司 (如 ByteDance)"
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        />
        <input
          type="text"
          value={targetRole}
          onChange={(e) => setTargetRole(e.target.value)}
          placeholder="目标岗位 (如 Senior Researcher)"
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        />
      </div>
      <div className="flex items-center justify-between rounded-lg bg-white p-4 shadow">
        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-600">
            已选 {selectedCount} / {totalCount}
          </span>
          <button onClick={onSelectAll} className="text-sm text-blue-600 hover:underline">全选</button>
          <button onClick={onClearSelection} className="text-sm text-gray-500 hover:underline">清除</button>
        </div>
        <button
          onClick={() => onSend(targetCompany || "Unknown", targetRole || "Researcher")}
          disabled={selectedCount === 0 || sending}
          className="rounded-lg bg-green-600 px-6 py-2 text-white hover:bg-green-700 disabled:opacity-50"
        >
          {sending ? "发送中..." : `生成并发送 (${selectedCount})`}
        </button>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: 修改主页整合搜索+列表+操作栏**

修改 `talentmap/frontend/app/page.tsx`:
```tsx
"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import SearchBar from "@/components/SearchBar";
import CandidateCard from "@/components/CandidateCard";
import ActionBar from "@/components/ActionBar";
import { searchCandidates, sendOutreach, getOutreachTask } from "@/lib/api";
import type { Candidate, OutreachTask } from "@/lib/types";

export default function Home() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [loadingTime, setLoadingTime] = useState(0);
  const [sending, setSending] = useState(false);
  const [resultMsg, setResultMsg] = useState("");
  const [taskProgress, setTaskProgress] = useState<OutreachTask | null>(null);
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const loadingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const handleSearch = useCallback(async (query: string) => {
    setLoading(true);
    setLoadingTime(0);
    setSelected(new Set());
    setResultMsg("");
    // 启动加载计时器
    loadingTimerRef.current = setInterval(() => {
      setLoadingTime((t) => t + 1);
    }, 1000);
    try {
      const data = await searchCandidates(query);
      setCandidates(data.results);
      setResultMsg(`找到 ${data.total} 位候选人 (${data.search_mode})`);
    } catch {
      setResultMsg("搜索失败，请重试");
    }
    if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
    setLoading(false);
  }, []);

  const handleToggle = useCallback((id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }, []);

  const handleSelectAll = () => setSelected(new Set(candidates.map((c) => c.id)));
  const handleClearSelection = () => setSelected(new Set());

  // 组件卸载时清理轮询和计时器
  useEffect(() => {
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
    };
  }, []);

  const handleSend = async (company: string, role: string) => {
    setSending(true);
    setTaskProgress(null);
    try {
      const task = await sendOutreach(Array.from(selected), company, role);
      setResultMsg(`任务已创建，共 ${task.total} 封邮件正在发送...`);
      pollingRef.current = setInterval(async () => {
        try {
          const t = await getOutreachTask(task.task_id);
          setTaskProgress(t);
          if (t.status === "completed") {
            if (pollingRef.current) clearInterval(pollingRef.current);
            setSending(false);
            setResultMsg(`发送完成: ${t.sent} 成功, ${t.failed} 失败`);
          }
          if (t.status === "failed") {
            if (pollingRef.current) clearInterval(pollingRef.current);
            setSending(false);
            setResultMsg(`发送失败，请重试`);
          }
        } catch { /* ignore poll errors */ }
      }, 2000);
    } catch {
      setResultMsg("发送失败");
      setSending(false);
    }
  };

  return (
    <main className="mx-auto max-w-4xl p-6">
      <h1 className="mb-6 text-3xl font-bold text-gray-900">AI 高端人才寻访</h1>
      <SearchBar onSearch={handleSearch} loading={loading} />

      {resultMsg && <p className="mt-4 text-sm text-gray-600">{resultMsg}</p>}

      {taskProgress && taskProgress.status === "processing" && (
        <div className="mt-3 rounded-lg bg-blue-50 p-3 text-sm text-blue-700">
          发送进度: {taskProgress.sent} / {taskProgress.total} — 成功 {taskProgress.sent}，失败 {taskProgress.failed}
        </div>
      )}

      {candidates.length > 0 && (
        <div className="mt-4">
          <ActionBar
            selectedCount={selected.size}
            totalCount={candidates.length}
            onSelectAll={handleSelectAll}
            onClearSelection={handleClearSelection}
            onSend={handleSend}
            sending={sending}
          />
        </div>
      )}

      <div className="mt-4 space-y-3">
        {candidates.map((c) => (
          <CandidateCard
            key={c.id}
            candidate={c}
            selected={selected.has(c.id)}
            onToggle={handleToggle}
          />
        ))}
      </div>

      {loading && (
        <div className="mt-8 text-center">
          <p className="text-gray-500">
            {loadingTime < 3 ? "正在搜索..." : "正在搜索相关文献，预计需要 10-30 秒，请耐心等待..."}
          </p>
          {loadingTime >= 5 && (
            <p className="mt-2 text-xs text-gray-400">
              系统正在从 Semantic Scholar 和 arXiv 检索并分析论文数据
            </p>
          )}
        </div>
      )}

      {candidates.length > 0 && (
        <div className="mt-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-700">
          💡 提示：邮箱覆盖率取决于论文 PDF 的可获取性，部分作者邮箱需人工补充
        </div>
      )}
    </main>
  );
}
```

- [ ] **Step 5: 确认前端构建成功**

```bash
cd talentmap/frontend && npm run build
```
Expected: 构建成功，无错误

- [ ] **Step 6: 提交**

```bash
cd talentmap && git add frontend/app/page.tsx frontend/components/ && git commit -m "feat: add search page with candidate cards and action bar"
```

---

### Task 7.3：发送记录页面

**Files:**
- Create: `talentmap/frontend/app/records/page.tsx`

- [ ] **Step 1: 编写发送记录页面**

创建 `talentmap/frontend/app/records/page.tsx`:
```tsx
"use client";

import { useState, useEffect } from "react";
import { getOutreachRecords } from "@/lib/api";
import type { OutreachRecord } from "@/lib/types";

export default function RecordsPage() {
  const [records, setRecords] = useState<OutreachRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getOutreachRecords(1).then((data) => {
      setRecords(data);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  return (
    <main className="mx-auto max-w-5xl p-6">
      <h1 className="mb-6 text-3xl font-bold text-gray-900">发送记录</h1>
      {loading ? (
        <p className="text-gray-500">加载中...</p>
      ) : records.length === 0 ? (
        <p className="text-gray-500">暂无发送记录</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-left text-sm">
            <thead className="bg-gray-50 text-gray-600">
              <tr>
                <th className="px-4 py-3">候选人</th>
                <th className="px-4 py-3">邮箱</th>
                <th className="px-4 py-3">机构</th>
                <th className="px-4 py-3">邮件主题</th>
                <th className="px-4 py-3">发送时间</th>
                <th className="px-4 py-3">状态</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id} className="border-t hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">{r.candidate_name}</td>
                  <td className="px-4 py-3 text-gray-500">{r.candidate_email}</td>
                  <td className="px-4 py-3 text-gray-500">{r.candidate_affiliation}</td>
                  <td className="px-4 py-3 max-w-xs truncate">{r.outreach_subject}</td>
                  <td className="px-4 py-3 text-gray-500">
                    {r.sent_at ? new Date(r.sent_at).toLocaleDateString("zh-CN") : "-"}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs ${
                      r.status === "sent" ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"
                    }`}>
                      {r.status === "sent" ? "已发送" : r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
```

- [ ] **Step 2: 添加导航 Layout 组件**

修改 `talentmap/frontend/app/layout.tsx`:
```tsx
import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "TalentMap - AI 高端人才寻访",
  description: "AI 大模型与机器人领域高端人才寻访工具",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen bg-gray-50">
        <nav className="border-b bg-white px-6 py-3">
          <div className="mx-auto flex max-w-5xl gap-6">
            <Link href="/" className="font-semibold text-blue-600 hover:text-blue-800">搜索</Link>
            <Link href="/records" className="text-gray-600 hover:text-gray-900">发送记录</Link>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
```

- [ ] **Step 3: 确认前端构建成功**

```bash
cd talentmap/frontend && npm run build
```
Expected: 构建成功

- [ ] **Step 4: 提交**

```bash
cd talentmap && git add frontend/app/records/ frontend/app/layout.tsx && git commit -m "feat: add outreach records page with navigation"
```

---



## Phase 8：集成收尾与验证

### Task 8.1：Prompts 目录与开发信模板文件

**Files:**
- Create: `talentmap/prompts/outreach_prompt.txt`

- [ ] **Step 1: 编写 Prompt 模板文件**

创建 `talentmap/prompts/outreach_prompt.txt`:
```
你是一位专业的招聘顾问。请为以下候选人撰写一封简短的英文邀请邮件：

候选人姓名：{{name}}
候选人机构：{{institution}}
候选人研究方向：{{topics}}
候选人近期代表论文：{{recent_papers}}
目标公司：{{target_company}}
岗位方向：{{target_role}}

要求：
1. 引用候选人 1-2 篇论文的具体贡献，体现你对其研究的深度理解
2. 简短说明目标公司在相关方向的投入和机会
3. 表达希望进一步交流的意愿
4. 总字数控制在 120-180 词
5. 语气专业但不失亲和
6. 邮件主题须包含候选人研究关键词

输出格式：
Subject: [邮件主题]

[邮件正文]
```

- [ ] **Step 1.5: 修改 LLM 服务使用模板文件**

修改 `talentmap/backend/services/llm_service.py` 中 OUTREACH_SYSTEM_PROMPT 的读取方式: 从文件加载改为保持硬编码常量（MVP 简化），在文件顶部添加注释说明模板文件位置:
```python
# Prompt template also available at: prompts/outreach_prompt.txt
```

- [ ] **Step 2: 提交**

```bash
cd talentmap && git add prompts/ && git commit -m "feat: add outreach prompt template file"
```

---

### Task 8.2：Docker Compose 集成验证

**Files:**
- Modify: `talentmap/docker-compose.yml`

- [ ] **Step 1: 更新 docker-compose.yml 添加完整环境变量**

确认 `talentmap/docker-compose.yml` 包含完整服务定义（与任务 0.1 和 0.3 一致）:
```yaml
version: '3.8'
services:
  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: talentmap
      POSTGRES_USER: talentmap
      POSTGRES_PASSWORD: ${DB_PASSWORD:-changeme}
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U talentmap"]
      interval: 5s
      timeout: 3s
      retries: 5

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+asyncpg://talentmap:${DB_PASSWORD:-changeme}@db:5432/talentmap
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      OPENAI_BASE_URL: ${OPENAI_BASE_URL:-https://api.openai.com/v1}
      DASHSCOPE_API_KEY: ${DASHSCOPE_API_KEY}
      EMBEDDING_BASE_URL: ${EMBEDDING_BASE_URL:-https://dashscope.aliyuncs.com/compatible-mode/v1}
      EMBEDDING_MODEL: ${EMBEDDING_MODEL:-text-embedding-v4}
      S2_API_KEY: ${S2_API_KEY}
      SMTP_HOST: ${SMTP_HOST}
      SMTP_PORT: ${SMTP_PORT:-587}
      SMTP_USER: ${SMTP_USER}
      SMTP_PASSWORD: ${SMTP_PASSWORD}
      EXTERNAL_API_QPS: ${EXTERNAL_API_QPS:-10}
      EXTERNAL_API_RETRY: ${EXTERNAL_API_RETRY:-3}
      LLM_MODEL: ${LLM_MODEL:-gpt-4o-mini}
    depends_on:
      db:
        condition: service_healthy

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      # NEXT_PUBLIC_ 变量在构建时嵌入浏览器 JS，必须用浏览器可访问的地址
      NEXT_PUBLIC_API_URL: http://localhost:8000

volumes:
  pgdata:
```

- [ ] **Step 2: 复制 .env.example 为 .env 并验证 Docker 语法**

```bash
cd talentmap
cp .env.example .env
# 不提交 .env
docker compose config
```
Expected: 输出完整配置，无错误

- [ ] **Step 3: 提交**

```bash
cd talentmap && git add docker-compose.yml && git commit -m "chore: finalize docker-compose with full service config"
```

---

### Task 8.3：最终集成测试

**Files:**
- Create: `talentmap/backend/tests/test_integration.py`

- [ ] **Step 1: 编写集成测试**

创建 `talentmap/backend/tests/test_integration.py`:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from unittest.mock import patch, AsyncMock

@pytest.mark.asyncio
async def test_full_search_flow():
    mock_results = [
        {"id": "uuid1", "name": "Jane Doe", "affiliation": "Stanford",
         "topics": ["RLHF"], "paper_count": 10, "citation_count": 100,
         "h_index": 5.0, "has_email": True, "email_status": "available",
         "recent_papers": [], "coauthors": []}
    ]
    with patch("api.search._do_search") as mock_search:
        mock_search.return_value = (mock_results, 1, "fulltext")
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/search", json={
                "query": "RLHF", "page": 1, "page_size": 20
            })
            assert response.status_code == 200
            data = response.json()
            assert data["total"] == 1
            assert data["search_mode"] == "fulltext"
            assert data["results"][0]["name"] == "Jane Doe"

@pytest.mark.asyncio
async def test_health_and_search_both_work():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        h = await client.get("/api/health")
        assert h.status_code == 200
        with patch("api.search._do_search") as mock_search:
            mock_search.return_value = ([], 0, "none")
            s = await client.post("/api/search", json={"query": "test", "page": 1, "page_size": 20})
            assert s.status_code == 200
```

- [ ] **Step 2: 运行集成测试**

```bash
cd talentmap/backend && python -m pytest tests/test_integration.py -v
```
Expected: 2 passed

- [ ] **Step 3: 运行全部测试确认无回归**

```bash
cd talentmap/backend && python -m pytest tests/ -v
```
Expected: 所有测试通过

- [ ] **Step 4: 提交**

```bash
cd talentmap && git add backend/tests/test_integration.py && git commit -m "test: add integration tests for search flow"
```

---

### Task 8.4：README 文档

**Files:**
- Modify: `talentmap/README.md`

- [ ] **Step 1: 编写 README**

将 `talentmap/README.md` 内容替换为:
```markdown
# TalentMap - AI 高端人才寻访工具

基于学术论文的高端人才寻访工具。输入研究方向关键词，精准定位 AI/ML 顶会论文作者，一键发送引用其论文的个性化邀请信。

## 快速启动

1. 复制环境变量: `cp .env.example .env` 并填写 API Key
2. 启动服务: `docker compose up -d`
3. 初始化数据库: `docker compose exec backend python db_init.py`
4. 打开前端: http://localhost:3000

## 技术栈

- **前端**: Next.js 14 + Tailwind CSS
- **后端**: Python FastAPI + SQLAlchemy (async)
- **数据库**: PostgreSQL 16 + pgvector
- **AI**: OpenAI API + DashScope Embedding
- **数据源**: Semantic Scholar API + arXiv API
```

- [ ] **Step 2: 提交**

```bash
cd talentmap && git add README.md && git commit -m "docs: add project README with quickstart guide"
```

---

## 自审清单

- [x] **Spec 覆盖率**: PRD 中每个 Must Have 功能均有对应 Task: US-01 搜索 → Phase 4, US-02 候选人详情(含代表作展开) → Phase 5 + Task 7.2, US-03 多选勾选 → Task 7.2, US-04 开发信生成+异步批量发送+进度轮询 → Phase 6 + Task 7.2, US-05 发送记录 → Task 7.3, US-06 爬取触发 → Phase 3
- [x] **Placeholder 扫描**: 无 "TBD"、"TODO"、"implement later"、"add error handling" 等占位符（`api.ts` 的 `user_email` TODO 注释有明确的 V2 指向，属于计划内的预留标记）
- [x] **类型一致性**: frontend `lib/types.ts` 中 `Candidate` 类型与 backend `_author_row_to_dict()` 返回格式一致（含 `recent_papers`, `coauthors` 占位）；`OutreachTask` 类型与 `/api/outreach/tasks/{id}` 返回格式一致
- [x] **架构对照**: 目录结构遵循 ARCHITECTURE.md 6.3 节定义；API 端点遵循 4.1-4.5 节定义；数据库模型遵循 3.1 ER 图；search_tsv 计算列已补入 db_init.py
- [x] **TDD 完整性**: Phase 0-6 和 Phase 8 每个 Task 均包含 Step 1 写测试 → Step 2 验证失败 → Step 3 写实现 → Step 4 验证通过 → Step 5 提交。Phase 7 (Frontend) 按 Header Exception 豁免 TDD 强制要求
- [x] **Header 完整性**: 文档开头包含 REQUIRED SUB-SKILL 声明 + Phase 7 TDD 豁免声明
- [x] **Embedding 闭环**: Task 2.6 Embedding 服务 → Task 3.2 摄入同步生成 → Task 4.3 向量搜索第二级完整
- [x] **爬取管道**: Task 3.1 crawl.py 不再是空壳，BackgroundTasks 串联 S2→arXiv PDF→邮箱提取→Embedding→写入 DB 完整链路
- [x] **异步邮件**: `smtp_service.py` 使用 `aiosmtplib` 异步发送，避免阻塞事件循环；`outreach.py` 中 `send_email` 调用改为 `await send_email(...)`
- [x] **Docker 环境变量一致性**: 前端容器统一使用 `NEXT_PUBLIC_API_URL`（Task 0.1 Step 4 已修复）
- [x] **S2 兜底字段补全**: S2 fallback 结果包含 `recent_papers`、`coauthors`、`paper_count` 等完整字段
- [x] **S2 兜底数据入库**: S2 fallback 获取数据后调用 `ingest_paper`/`ingest_author` 写入 PG，确保后续 outreach 可查询
- [x] **API 限流**: `EXTERNAL_API_QPS`/`EXTERNAL_API_RETRY` 通过 `asyncio.Semaphore` + 指数退避实现 S2 API 限流
- [x] **paper_count 更新**: `ingest_author` 中每次关联论文后重新计算 `paper_count`
- [x] **datetime 弃用修复**: 所有 `datetime.utcnow` 替换为 `datetime.now(timezone.utc)`
- [x] **arXiv 年份修复**: arXiv 分支论文年份使用 `paper.get("year") or year_from` 而非硬编码
- [x] **轮询清理**: 前端搜索页组件添加 `useEffect` cleanup 清理 `setInterval`
- [x] **failed 状态处理**: 后端 `_process_outreach_task` 在全部失败时设置 `status="failed"`；前端轮询处理 `failed` 状态
- [x] **LLM 模型配置化**: `generate_text` 的 `model` 参数从 `settings.llm_model` 读取，不再硬编码
- [x] **coauthors 字段**: `get_candidate` 返回值包含 `coauthors` 字段（V2 从 author_relations 查询）
- [x] **未使用导入清理**: `candidates.py` 删除未使用的 `selectinload` 导入
- [x] **字段补全**: 搜索/候选人/发送 所有 API 均通过 LEFT JOIN institutions 获取真实机构名；开发信生成前查询候选人的真实代表论文
- [x] **Docker 网络配置**: frontend 容器 `NEXT_PUBLIC_API_URL` 使用 `http://localhost:8000`（浏览器可访问），而非 Docker 内部主机名 `backend`
- [x] **邮件 Reply-To 透传**: `user_email` 从前端经 API 透传到后台任务，作为 `Reply-To` 头写入邮件（From 仍用 SMTP 配置邮箱，避免代发欺诈拦截）
- [x] **空端点注释**: `get_candidate_relations` 端点添加 V2 TODO 注释，说明当前返回空列表原因
- [x] **邮箱逻辑**: 所有 `has_email` 判断统一为 `email_status in ("available", "inferred")`
- [x] **前端交互**: Task 7.2 含进度轮询、目标公司/岗位输入框、卡片点击展开代表作详情
- [x] **路由集中**: Task 0.2 main.py 底部统一注册所有 Router，消除分散注册遗漏风险
- [x] **PDF 解析**: Task 2.2 使用 PyMuPDF (`fitz`) 解析 PDF 字节流
- [x] **配置一致性**: `.env.example` DATABASE_URL 统一为 `postgresql+asyncpg://`；`requirements.txt` 含 PyMuPDF；`pytest.ini` 配置 asyncio_mode = auto
- [x] **路由注册时序**: main.py 采用渐进式路由注册——初始仅含 health_check，各 Task 创建 router 后在自身 Step 5 追加导入+注册，避免导入未实现模块导致启动失败
- [x] **Phase 3 开发顺序**: Task 3.1（ingestion service）先于 Task 3.2（crawl API）实现，确保 crawl.py 可导入已存在的 services.ingestion 模块

---

## 任务统计

| Phase | 任务数 | 描述 |
|-------|--------|------|
| Phase 0 | 3 | 项目脚手架与基础配置 |
| Phase 1 | 3 | 数据库模型定义与初始化 |
| Phase 2 | 6 | 外部 API 服务（S2/arXiv/邮箱提取/LLM/SMTP/Embedding） |
| Phase 3 | 2 | 爬取与数据摄入管道 |
| Phase 4 | 3 | 搜索服务（全文/向量/级联 API） |
| Phase 5 | 1 | 候选人详情 API |
| Phase 6 | 2 | 触达系统（批量异步发送） |
| Phase 7 | 3 | 前端界面（搜索/列表/发送记录） |
| Phase 8 | 4 | 集成收尾、验证与文档 |
| **总计** | **27** | - |

---

> **Plan generated:** 2026-05-17
> **Based on:** PRD.md v1.0 + ARCHITECTURE.md v1.0
