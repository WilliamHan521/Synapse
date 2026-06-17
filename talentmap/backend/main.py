import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="TalentMap API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
async def health_check():
    return {"status": "ok"}


from services.llm_service import get_opencode_health

@app.get("/api/health/llm")
async def llm_health():
    return await get_opencode_health()

# Router registration — added incrementally
from api.crawl import router as crawl_router
app.include_router(crawl_router)

from api.search import router as search_router
app.include_router(search_router)

from api.candidates import router as candidates_router
app.include_router(candidates_router)

from api.outreach import router as outreach_router
app.include_router(outreach_router)

from api.embedding import router as embedding_router
app.include_router(embedding_router)

from api.embeddings import router as embeddings_router
app.include_router(embeddings_router)

from api.categories import router as categories_router
app.include_router(categories_router)

from api.crawl_github import router as crawl_github_router
app.include_router(crawl_github_router)

from api.search_github import router as search_github_router
app.include_router(search_github_router)

from api.verify_github import router as verify_github_router
app.include_router(verify_github_router)

from api.companies import router as companies_router
app.include_router(companies_router)

from api.keywords import router as keywords_router
app.include_router(keywords_router)

from api.search_history import router as search_history_router
app.include_router(search_history_router)

from api.academic_search import router as academic_search_router
app.include_router(academic_search_router)

from api.job_presets import router as job_presets_router
app.include_router(job_presets_router)

from api.verify_paper import router as verify_paper_router
app.include_router(verify_paper_router)