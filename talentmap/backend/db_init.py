import asyncio
from sqlalchemy import text
from models.base import engine, Base
from models.database import (
    Institution, Topic, Author, Paper, AuthorPaper,
    AuthorTopic, AuthorRelation, PaperCitation, SendJob,
    TalentCategory, PaperCategory, AuthorCategory, OutreachRecord,
    GithubAuthor, GithubAuthorRepo, GithubRepo, GithubRepoState, GithubSearchHistory,
    KeywordConversionRecord, CandidateEmbedding, SearchHistory, JobPreset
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
            ALTER TABLE papers ALTER COLUMN created_at TYPE TIMESTAMP WITH TIME ZONE
            USING created_at AT TIME ZONE 'UTC'
        """))
        await conn.execute(text("""
            ALTER TABLE authors ALTER COLUMN last_updated TYPE TIMESTAMP WITH TIME ZONE
            USING last_updated AT TIME ZONE 'UTC'
        """))
        await conn.execute(text("""
            ALTER TABLE outreach_records ALTER COLUMN sent_at TYPE TIMESTAMP WITH TIME ZONE
            USING sent_at AT TIME ZONE 'UTC'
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
        await conn.execute(text("ALTER TABLE papers ADD COLUMN IF NOT EXISTS url TEXT"))
        await conn.execute(text("ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS papers_used JSON DEFAULT '[]'::json"))
        await conn.execute(text("ALTER TABLE outreach_records ADD COLUMN IF NOT EXISTS job_id UUID REFERENCES send_jobs(id)"))
        await conn.execute(text("ALTER TABLE authors ADD COLUMN IF NOT EXISTS email_verified BOOLEAN DEFAULT FALSE"))
        await conn.execute(text("ALTER TABLE keyword_conversion_records ADD COLUMN IF NOT EXISTS user_id TEXT DEFAULT 'admin'"))
        await conn.execute(text("ALTER TABLE keyword_conversion_records ADD COLUMN IF NOT EXISTS record_name TEXT DEFAULT ''"))
        await conn.execute(text("UPDATE keyword_conversion_records SET record_name = '' WHERE record_name IS NULL"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS sub_category TEXT"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS repos JSON DEFAULT '{}'::json"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_verified BOOLEAN DEFAULT NULL"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_evaluation TEXT"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_match_reason TEXT"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS llm_score INTEGER"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS skill_tags JSON DEFAULT '{}'::json"))

    async with engine.begin() as conn:
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_outreach_job_id ON outreach_records(job_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_send_jobs_company_role ON send_jobs(company, role)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_paper_categories_paper ON paper_categories(paper_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_author_categories_author ON author_categories(author_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_talent_categories_lookup ON talent_categories(category, sub_category)"))
        await conn.execute(text("DROP INDEX IF EXISTS idx_papers_embedding"))
        await conn.execute(text("ALTER TABLE papers DROP COLUMN IF EXISTS embedding"))
        await conn.execute(text("ALTER TABLE papers ADD COLUMN embedding vector(1024)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_papers_embedding ON papers USING hnsw (embedding vector_cosine_ops)"))
    async with engine.begin() as conn:
        await conn.execute(text("COMMENT ON TABLE papers IS '学术论文主表'"))
        await conn.execute(text("COMMENT ON COLUMN papers.id IS '论文唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN papers.title IS '论文标题'"))
        await conn.execute(text("COMMENT ON COLUMN papers.abstract IS '论文摘要'"))
        await conn.execute(text("COMMENT ON COLUMN papers.doi IS '数字对象唯一标识符（DOI）'"))
        await conn.execute(text("COMMENT ON COLUMN papers.url IS '论文页面链接'"))
        await conn.execute(text("COMMENT ON COLUMN papers.arxiv_id IS 'arXiv 预印本 ID'"))
        await conn.execute(text("COMMENT ON COLUMN papers.venue IS '发表会议或期刊名称'"))
        await conn.execute(text("COMMENT ON COLUMN papers.year IS '发表年份'"))
        await conn.execute(text("COMMENT ON COLUMN papers.citation_count IS '被引用次数'"))
        await conn.execute(text("COMMENT ON COLUMN papers.embedding IS '论文语义向量（1024维）'"))
        await conn.execute(text("COMMENT ON COLUMN papers.topics IS '论文主题标签数组'"))
        await conn.execute(text("COMMENT ON COLUMN papers.authors_raw IS '原始作者数据（JSON）'"))
        await conn.execute(text("COMMENT ON COLUMN papers.s2_raw IS 'Semantic Scholar 原始返回数据（JSON）'"))
        await conn.execute(text("COMMENT ON COLUMN papers.created_at IS '记录创建时间'"))
        await conn.execute(text("COMMENT ON COLUMN papers.search_tsv IS '全文搜索索引向量（tsvector）'"))

        await conn.execute(text("COMMENT ON TABLE authors IS '学者主表'"))
        await conn.execute(text("COMMENT ON COLUMN authors.id IS '作者唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN authors.name IS '作者姓名'"))
        await conn.execute(text("COMMENT ON COLUMN authors.s2_author_id IS 'Semantic Scholar 作者 ID'"))
        await conn.execute(text("COMMENT ON COLUMN authors.institution_id IS '所属机构 ID（外键 → institutions）'"))
        await conn.execute(text("COMMENT ON COLUMN authors.email IS '作者邮箱'"))
        await conn.execute(text("COMMENT ON COLUMN authors.email_status IS '邮箱状态：missing/found/verified'"))
        await conn.execute(text("COMMENT ON COLUMN authors.email_source IS '邮箱来源：arxiv_pdf/s2_affiliation/manual'"))
        await conn.execute(text("COMMENT ON COLUMN authors.keywords IS '研究关键词数组'"))
        await conn.execute(text("COMMENT ON COLUMN authors.paper_count IS '论文总数'"))
        await conn.execute(text("COMMENT ON COLUMN authors.citation_count IS '总被引次数'"))
        await conn.execute(text("COMMENT ON COLUMN authors.h_index IS 'H 指数'"))
        await conn.execute(text("COMMENT ON COLUMN authors.s2_raw IS 'Semantic Scholar 原始数据（JSON）'"))
        await conn.execute(text("COMMENT ON COLUMN authors.last_updated IS '最后更新时间'"))

        await conn.execute(text("COMMENT ON TABLE institutions IS '机构表'"))
        await conn.execute(text("COMMENT ON COLUMN institutions.id IS '机构唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN institutions.name IS '机构名称'"))
        await conn.execute(text("COMMENT ON COLUMN institutions.domain IS '机构域名（如 mit.edu）'"))

        await conn.execute(text("COMMENT ON TABLE topics IS '研究主题表'"))
        await conn.execute(text("COMMENT ON COLUMN topics.id IS '主题唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN topics.name IS '主题名称'"))
        await conn.execute(text("COMMENT ON COLUMN topics.category IS '主题分类（如 AI/ML）'"))

        await conn.execute(text("COMMENT ON TABLE author_papers IS '作者-论文关联表（多对多）'"))
        await conn.execute(text("COMMENT ON COLUMN author_papers.author_id IS '作者 ID（外键 → authors）'"))
        await conn.execute(text("COMMENT ON COLUMN author_papers.paper_id IS '论文 ID（外键 → papers）'"))
        await conn.execute(text("COMMENT ON COLUMN author_papers.author_order IS '作者排序序号（1=第一作者）'"))
        await conn.execute(text("COMMENT ON COLUMN author_papers.author_email IS '该作者在该论文中使用的邮箱'"))

        await conn.execute(text("COMMENT ON TABLE author_topics IS '作者-主题关联表（多对多）'"))
        await conn.execute(text("COMMENT ON COLUMN author_topics.author_id IS '作者 ID（外键 → authors）'"))
        await conn.execute(text("COMMENT ON COLUMN author_topics.topic_id IS '主题 ID（外键 → topics）'"))
        await conn.execute(text("COMMENT ON COLUMN author_topics.relevance_score IS '作者与主题的相关度评分'"))

        await conn.execute(text("COMMENT ON TABLE author_relations IS '作者合作关系表'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.id IS '关系唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.source_author_id IS '源作者 ID（外键 → authors）'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.target_author_id IS '目标作者 ID（外键 → authors）'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.relation_type IS '关系类型（如 coauthor）'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.weight IS '关系权重'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.first_year IS '首次合作年份'"))
        await conn.execute(text("COMMENT ON COLUMN author_relations.last_year IS '最近合作年份'"))

        await conn.execute(text("COMMENT ON TABLE paper_citations IS '论文引用关系表'"))
        await conn.execute(text("COMMENT ON COLUMN paper_citations.citing_paper_id IS '施引论文 ID（外键 → papers）'"))
        await conn.execute(text("COMMENT ON COLUMN paper_citations.cited_paper_id IS '被引论文 ID（外键 → papers）'"))
        await conn.execute(text("COMMENT ON COLUMN paper_citations.year IS '引用年份'"))

        await conn.execute(text("COMMENT ON TABLE send_jobs IS '发送任务/岗位表'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.id IS '任务唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.company IS '目标公司名称'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.role IS '目标职位名称'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.jd IS '职位描述（JD）'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.created_at IS '创建时间'"))
        await conn.execute(text("COMMENT ON COLUMN send_jobs.updated_at IS '最后更新时间'"))

        await conn.execute(text("COMMENT ON TABLE talent_categories IS 'AI人才分类体系表'"))
        await conn.execute(text("COMMENT ON COLUMN talent_categories.id IS '分类唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN talent_categories.category IS '大类名称'"))
        await conn.execute(text("COMMENT ON COLUMN talent_categories.sub_category IS '子类名称'"))
        await conn.execute(text("COMMENT ON COLUMN talent_categories.scarcity_score IS '人才稀缺度评分（1-10）'"))

        await conn.execute(text("COMMENT ON TABLE paper_categories IS '论文-分类关联表'"))
        await conn.execute(text("COMMENT ON COLUMN paper_categories.paper_id IS '论文ID（外键→papers）'"))
        await conn.execute(text("COMMENT ON COLUMN paper_categories.sub_category IS '子类名称'"))

        await conn.execute(text("COMMENT ON TABLE author_categories IS '作者-分类关联表'"))
        await conn.execute(text("COMMENT ON COLUMN author_categories.author_id IS '作者ID（外键→authors）'"))
        await conn.execute(text("COMMENT ON COLUMN author_categories.sub_category IS '子类名称'"))

        await conn.execute(text("COMMENT ON TABLE outreach_records IS '外联记录表'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.id IS '外联记录唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.batch_id IS '外联批次 ID'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.job_id IS '所属发送任务 ID（外键 → send_jobs）'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.author_id IS '作者 ID（外键 → authors）'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.candidate_name IS '候选人姓名'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.candidate_email IS '候选人邮箱'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.candidate_affiliation IS '候选人所属机构'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.candidate_topics IS '候选人研究主题数组'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.papers_used IS '邮件引用的论文信息（JSON 数组）'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.outreach_subject IS '外联邮件主题'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.outreach_body IS '外联邮件正文'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.target_company IS '目标公司名称'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.target_role IS '目标职位名称'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.sent_at IS '邮件发送时间'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.status IS '发送状态：pending/sent/failed'"))
        await conn.execute(text("COMMENT ON COLUMN outreach_records.error_message IS '发送失败时的错误信息'"))
    async with engine.begin() as conn:
        await conn.execute(text("COMMENT ON TABLE github_authors IS 'GitHub 来源的候选人表'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.id IS '唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.email IS 'git config 邮箱（底层真实邮箱）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.name IS 'git config 名字'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.github_id IS 'GitHub 用户 ID'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.github_username IS 'GitHub 登录名'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.github_url IS 'GitHub 个人主页 URL'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.avatar_url IS 'GitHub 头像 URL'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.company IS '当前公司（GitHub profile）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.blog IS '个人博客/网站'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.location IS '地理位置'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.bio IS '个人简介'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.search_query IS '发现时的搜索关键词'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.search_mode IS '搜索模式 name/topic'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.repo_names IS '贡献过的仓库名列表'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.repos IS '贡献过的仓库详情（name→{description, stars, html_url}）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.llm_verified IS 'LLM 验证结果：true=通过, false=不匹配, null=未验证'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.llm_evaluation IS 'LLM 评价摘要'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.llm_match_reason IS 'LLM 匹配原因摘要'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.commit_count IS '累计 commit 数'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.sub_category IS '所属子类（关联 talent_categories.sub_category）'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.first_seen IS '首次发现时间'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.last_updated IS '最后更新时间'"))
        await conn.execute(text("COMMENT ON COLUMN github_authors.raw_data IS 'GitHub API 原始响应'"))

        await conn.execute(text("COMMENT ON TABLE github_repo_state IS 'GitHub 仓库处理状态（用于去重和增量续传）'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.repo_full_name IS '仓库全名（owner/repo）'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.newest_sha IS '最新处理过的 commit SHA'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.newest_date IS '最新处理过的 commit 日期'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.oldest_sha IS '最旧处理过的 commit SHA'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.oldest_date IS '最旧 commit 的日期'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.processed_count IS '累计处理 commit 数'"))
        await conn.execute(text("COMMENT ON COLUMN github_repo_state.last_checked IS '最近检查时间'"))

        await conn.execute(text("COMMENT ON TABLE keyword_conversion_records IS '关键词转换记录表'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.id IS '唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.user_id IS '用户 ID（当前默认 admin）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.record_name IS '用户自定义记录名称'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.keyword IS '用户输入的核心关键字'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.company_name IS '用户输入的公司名称（选填）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.job_title IS '用户输入的职位名称（选填）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.job_jd IS '用户输入的职位 JD（选填）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.additional_info IS '用户输入的附加信息（选填）'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.general_keywords IS 'LLM 生成的通用搜索关键字列表'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.github_keywords IS 'LLM 生成的 GitHub 搜索串列表'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.s2_keywords IS 'LLM 生成的 S2 论文搜索串列表'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.competitor_companies IS 'LLM 生成的竞品公司列表'"))
        await conn.execute(text("COMMENT ON COLUMN keyword_conversion_records.created_at IS '记录创建时间'"))

        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS candidate_embeddings (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                source_type TEXT NOT NULL,
                source_id UUID NOT NULL,
                email TEXT NOT NULL,
                name TEXT,
                summary_text TEXT,
                embedding vector(1024),
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW(),
                UNIQUE(source_type, source_id)
            )
        """))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_candidate_embeddings_source ON candidate_embeddings(source_type)"))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_candidate_embeddings_embedding
            ON candidate_embeddings USING hnsw (embedding vector_cosine_ops)
        """))
        await conn.execute(text("""
            ALTER TABLE candidate_embeddings ADD COLUMN IF NOT EXISTS summary_tsv tsvector
            GENERATED ALWAYS AS (to_tsvector('english', coalesce(summary_text,''))) STORED
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_candidate_embeddings_tsv
            ON candidate_embeddings USING gin (summary_tsv)
        """))
        await conn.execute(text("COMMENT ON TABLE candidate_embeddings IS '候选人统一向量库'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.id IS '唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.source_type IS '来源类型：papers/github'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.source_id IS '来源表主键ID（authors.id 或 github_authors.id）'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.email IS '候选人邮箱'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.name IS '候选人姓名'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.summary_text IS '向量化用的人选汇总文本'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.embedding IS '候选人语义向量（1024维）'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.created_at IS '创建时间'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.updated_at IS '更新时间'"))
        await conn.execute(text("COMMENT ON COLUMN candidate_embeddings.summary_tsv IS '全文搜索索引向量（tsvector）'"))

        await conn.execute(text("COMMENT ON TABLE github_search_history IS 'GitHub 搜索历史记录'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.id IS '唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.search_query IS '搜索关键词'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.search_mode IS '搜索模式 name/topic'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.repos_found IS '本次找到的仓库数'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.repos_skipped IS '因已处理而跳过的仓库数'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.people_new IS '本次新增人数'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.people_total IS '累计总人数'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.duration_seconds IS '搜索耗时（秒）'"))
        await conn.execute(text("COMMENT ON COLUMN github_search_history.created_at IS '创建时间'"))

        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS search_history (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                user_id TEXT NOT NULL DEFAULT 'admin',
                record_name TEXT NOT NULL,
                tab_type TEXT NOT NULL,
                search_params JSON NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_search_history_user ON search_history(user_id, tab_type)"))
        await conn.execute(text("COMMENT ON TABLE search_history IS '搜索历史记录'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.id IS '唯一标识（UUID）'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.user_id IS '用户 ID'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.record_name IS '记录名称'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.tab_type IS '标签页类型：local/academic'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.search_params IS '搜索参数（JSON）'"))
        await conn.execute(text("COMMENT ON COLUMN search_history.created_at IS '创建时间'"))

        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS query_embedding_cache (
                query_text TEXT PRIMARY KEY,
                embedding vector(1024) NOT NULL,
                hit_count INTEGER DEFAULT 1,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                last_used_at TIMESTAMPTZ DEFAULT NOW()
            )
        """))
        await conn.execute(text("COMMENT ON TABLE query_embedding_cache IS '搜索查询向量缓存'"))
        await conn.execute(text("COMMENT ON COLUMN query_embedding_cache.query_text IS '查询原文'"))
        await conn.execute(text("COMMENT ON COLUMN query_embedding_cache.embedding IS '查询向量（1024维）'"))
        await conn.execute(text("COMMENT ON COLUMN query_embedding_cache.hit_count IS '命中次数'"))
        await conn.execute(text("COMMENT ON COLUMN query_embedding_cache.created_at IS '首次创建时间'"))
        await conn.execute(text("COMMENT ON COLUMN query_embedding_cache.last_used_at IS '最后使用时间'"))

        # 新表：github_repos + github_author_repos
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS github_repos (
                repo_full_name TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                owner TEXT NOT NULL,
                description TEXT,
                language TEXT,
                topics TEXT[] DEFAULT '{}',
                stars INTEGER DEFAULT 0,
                html_url TEXT,
                fork BOOLEAN DEFAULT FALSE,
                pushed_at TIMESTAMPTZ,
                crawled_at TIMESTAMPTZ DEFAULT NOW()
            )
        """))
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS github_author_repos (
                author_id UUID REFERENCES github_authors(id) ON DELETE CASCADE,
                repo_full_name TEXT REFERENCES github_repos(repo_full_name),
                is_own BOOLEAN DEFAULT FALSE,
                commit_count INTEGER DEFAULT 0,
                recent_commits TEXT[] DEFAULT '{}',
                first_commit_at TIMESTAMPTZ,
                last_commit_at TIMESTAMPTZ,
                PRIMARY KEY (author_id, repo_full_name)
            )
        """))
        # github_authors 新增字段
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS followers INTEGER DEFAULT 0"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS public_repos INTEGER DEFAULT 0"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS hireable BOOLEAN DEFAULT NULL"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS account_created_at TIMESTAMPTZ"))
        await conn.execute(text("ALTER TABLE github_authors ADD COLUMN IF NOT EXISTS twitter_username TEXT"))
    print("Database initialized successfully.")

if __name__ == "__main__":
    asyncio.run(init_db())
