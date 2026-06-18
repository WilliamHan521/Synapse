import type { SearchResult, AcademicSearchResult, OutreachTask, OutreachRecord, GenerateResult, SendJob, CategoryGroup, GithubCandidate, KeywordInput, KeywordResult, KeywordSaveInput, KeywordSaveResult, KeywordHistoryItem, KeywordHistoryDetail, CrawlResponse, SearchHistoryItem, SearchHistoryDetail, CompanyInfo, CompanyPeopleResult, LlmHealth, JobPreset, VerifyResult, PaperVerifyResult } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function searchCandidates(
  query: string, page = 1, emailFilter = "all",
  category?: string, subCategory?: string, company?: string,
  useCandidateVectors?: boolean,
  searchMode?: string,
): Promise<SearchResult> {
  const body: Record<string, unknown> = { query, page, page_size: 20, min_papers: 1, sort_by: "relevance", email_filter: emailFilter };
  if (category) body.category = category;
  if (subCategory) body.sub_category = subCategory;
  if (company) body.company = company;
  if (useCandidateVectors) body.use_candidate_vectors = true;
  if (searchMode) body.search_mode = searchMode;
  const res = await fetch(`${API_BASE}/api/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.statusText}`);
  return res.json();
}

export async function academicSearch(params: {
  query: string;
  max_papers: number;
  year_from: number;
  year_to?: number;
  offset: number;
  fields_of_study?: string | null;
  filter_chinese: boolean;
}): Promise<AcademicSearchResult> {
  const res = await fetch(`${API_BASE}/api/academic-search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`Academic search failed: ${res.statusText}`);
  return res.json();
}

export async function getCandidatePapers(id: string) {
  const res = await fetch(`${API_BASE}/api/candidates/${id}/papers`);
  if (!res.ok) return [];
  return res.json();
}

export async function createJob(company: string, role: string, jd = ""): Promise<{ id: string; company: string; role: string; jd: string }> {
  const res = await fetch(`${API_BASE}/api/outreach/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ company, role, jd }),
  });
  if (!res.ok) throw new Error(`Create job failed: ${res.statusText}`);
  return res.json();
}

export async function listJobs(): Promise<SendJob[]> {
  const res = await fetch(`${API_BASE}/api/outreach/jobs`);
  if (!res.ok) return [];
  return res.json();
}

export async function searchGithubCandidates(params: {
  query: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  email_filter?: string;
  verify_filter?: string;
  company?: string | null;
  has_contact?: boolean;
  search_mode?: string | null;
  location?: string | null;
  sub_category?: string | null;
  use_candidate_vectors?: boolean;
}): Promise<{ total: number; results: GithubCandidate[]; _cache_hit?: boolean }> {
  const res = await fetch(`${API_BASE}/api/github/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`GitHub search failed: ${res.statusText}`);
  return res.json();
}

export async function fetchCategories(): Promise<CategoryGroup[]> {
  const res = await fetch(`${API_BASE}/api/categories`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchCompanies(): Promise<string[]> {
  const res = await fetch(`${API_BASE}/api/companies`);
  if (!res.ok) return [];
  const data = await res.json();
  return (data.companies || []).map((c: CompanyInfo) => c.name);
}

export async function fetchCompanyList(search?: string): Promise<CompanyInfo[]> {
  const params = new URLSearchParams();
  if (search) params.set("search", search);
  const res = await fetch(`${API_BASE}/api/companies?${params}`);
  if (!res.ok) return [];
  const data = await res.json();
  return data.companies || [];
}

export async function fetchCompanyPeople(
  company: string,
  source: "all" | "papers" | "github" = "all",
  page = 1,
  pageSize = 20,
): Promise<CompanyPeopleResult> {
  const res = await fetch(
    `${API_BASE}/api/companies/${encodeURIComponent(company)}/people?source=${source}&page=${page}&page_size=${pageSize}`,
  );
  if (!res.ok) throw new Error(`Fetch company people failed: ${res.statusText}`);
  return res.json();
}

export async function triggerEmbeddingBackfill(): Promise<{ status: string; message: string }> {
  const res = await fetch(`${API_BASE}/api/embeddings/backfill`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error(`Backfill failed: ${res.statusText}`);
  return res.json();
}

export async function saveSearchHistory(params: {
  record_name: string;
  tab_type: string;
  search_params: Record<string, unknown>;
  user_id?: string;
}): Promise<{ id: string; record_name: string; created_at: string }> {
  const res = await fetch(`${API_BASE}/api/search/history`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...params, user_id: params.user_id || "admin" }),
  });
  if (!res.ok) throw new Error(`Save history failed: ${res.statusText}`);
  return res.json();
}

export async function updateSearchHistory(id: string, params: {
  record_name: string;
  tab_type: string;
  search_params: Record<string, unknown>;
  user_id?: string;
}): Promise<{ id: string; record_name: string; created_at: string }> {
  const res = await fetch(`${API_BASE}/api/search/history/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...params, user_id: params.user_id || "admin" }),
  });
  if (!res.ok) throw new Error(`Update history failed: ${res.statusText}`);
  return res.json();
}

export async function fetchSearchHistory(tabType?: string): Promise<SearchHistoryItem[]> {
  const params = new URLSearchParams({ user_id: "admin" });
  if (tabType) params.set("tab_type", tabType);
  const res = await fetch(`${API_BASE}/api/search/history?${params}`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchSearchHistoryDetail(id: string): Promise<SearchHistoryDetail> {
  const res = await fetch(`${API_BASE}/api/search/history/${id}`);
  if (!res.ok) throw new Error(`Fetch history detail failed: ${res.statusText}`);
  return res.json();
}

export async function deleteSearchHistory(id: string): Promise<void> {
  await fetch(`${API_BASE}/api/search/history/${id}`, { method: "DELETE" });
}

export async function triggerCrawl(params: {
  source: string;
  query: string;
  max_papers: number;
  year_from: number;
  year_to: number;
  offset: number;
  fields_of_study?: string | null;
  skip_embedding: boolean;
  filter_chinese: boolean;
  sub_category?: string;
}): Promise<CrawlResponse> {
  const body: Record<string, unknown> = {
    source: params.source,
    query: params.query,
    max_papers: params.max_papers,
    year_from: params.year_from,
    year_to: params.year_to,
    offset: params.offset,
    skip_embedding: params.skip_embedding,
    filter_chinese: params.filter_chinese,
  };
  if (params.fields_of_study) body.fields_of_study = params.fields_of_study;
  if (params.sub_category) body.sub_category = params.sub_category;
  const res = await fetch(`${API_BASE}/api/crawl`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Crawl failed: ${res.statusText}`);
  return res.json();
}

export async function triggerGithubCrawl(params: {
  query: string;
  search_mode: string;
  max_people: number;
  max_repos: number;
  max_commits: number;
  min_stars: number;
  commit_since?: string | null;
  filter_chinese: boolean;
  skip_searched: boolean;
  auto_verify?: boolean;
  sub_category?: string;
}): Promise<{ status: string; people_found: number; dedup_count: number; repos_checked: number; repos_skipped: number; repo_logs: { repo: string; stars: number; description: string; commits_checked: number; total_commits: number; people_found: number; skipped: boolean; skip_reason: string | null }[]; results: GithubCandidate[] }> {
  const res = await fetch(`${API_BASE}/api/crawl/github`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...params, sync: true }),
  });
  if (!res.ok) throw new Error(`GitHub crawl failed: ${res.statusText}`);
  return res.json();
}

export async function generateDrafts(
  candidateIds: string[],
  targetCompany: string,
  targetRole: string,
  jd = "",
  requirements = "",
  source = "papers",
): Promise<GenerateResult> {
  const res = await fetch(`${API_BASE}/api/outreach/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      candidate_ids: candidateIds,
      target_company: targetCompany,
      target_role: targetRole,
      jd,
      requirements,
      source,
      job_id: undefined,
    }),
  });
  if (!res.ok) throw new Error(`Generate failed: ${res.statusText}`);
  return res.json();
}

export async function generateDraftsWithJob(
  candidateIds: string[],
  targetCompany: string,
  targetRole: string,
  jobId: string,
  jd = "",
  requirements = "",
  source = "papers",
): Promise<GenerateResult> {
  const res = await fetch(`${API_BASE}/api/outreach/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      candidate_ids: candidateIds,
      target_company: targetCompany,
      target_role: targetRole,
      jd,
      requirements,
      source,
      job_id: jobId,
    }),
  });
  if (!res.ok) throw new Error(`Generate failed: ${res.statusText}`);
  return res.json();
}

export async function updateDraft(recordId: string, subject: string, body: string): Promise<{ record_id: string; status: string }> {
  const res = await fetch(`${API_BASE}/api/outreach/drafts/${recordId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject, body }),
  });
  if (!res.ok) throw new Error(`Update draft failed: ${res.statusText}`);
  return res.json();
}

export async function sendOutreachWithJob(
  candidateIds: string[],
  targetCompany: string,
  targetRole: string,
  jobId: string,
  jd = "",
  requirements = "",
  source = "papers",
): Promise<OutreachTask> {
  const res = await fetch(`${API_BASE}/api/outreach/send`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      candidate_ids: candidateIds,
      target_company: targetCompany,
      target_role: targetRole,
      jd,
      requirements,
      source,
      job_id: jobId,
      user_email: "user@example.com",
      user_name: "Recruiter",
    }),
  });
  if (!res.ok) throw new Error(`Outreach failed: ${res.statusText}`);
  return res.json();
}

export async function sendOutreach(
  candidateIds: string[],
  targetCompany: string,
  targetRole: string,
  jd = "",
  requirements = "",
  source = "papers",
): Promise<OutreachTask> {
  const res = await fetch(`${API_BASE}/api/outreach/send`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      candidate_ids: candidateIds,
      target_company: targetCompany,
      target_role: targetRole,
      jd,
      requirements,
      source,
      user_email: "user@example.com",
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

export async function generateKeywords(input: KeywordInput): Promise<KeywordResult> {
  const res = await fetch(`${API_BASE}/api/keywords/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    const errBody = await res.text().catch(() => "");
    throw new Error(`关键词生成失败: ${res.status} ${errBody}`);
  }
  return res.json();
}

export async function saveKeywords(input: KeywordSaveInput): Promise<KeywordSaveResult> {
  const res = await fetch(`${API_BASE}/api/keywords/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    const errBody = await res.text().catch(() => "");
    throw new Error(`保存失败: ${res.status} ${errBody}`);
  }
  return res.json();
}

export async function fetchKeywordHistory(userId = "admin"): Promise<KeywordHistoryItem[]> {
  const res = await fetch(`${API_BASE}/api/keywords/history?user_id=${userId}`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchKeywordHistoryDetail(recordId: string): Promise<KeywordHistoryDetail> {
  const res = await fetch(`${API_BASE}/api/keywords/history/${recordId}`);
  if (!res.ok) throw new Error(`获取记录详情失败: ${res.statusText}`);
  return res.json();
}

export async function deleteKeywordHistory(id: string): Promise<void> {
  await fetch(`${API_BASE}/api/keywords/history/${id}`, { method: "DELETE" });
}

export async function deleteAllKeywordHistory(): Promise<void> {
  await fetch(`${API_BASE}/api/keywords/history?user_id=admin`, { method: "DELETE" });
}

export async function deleteAllSearchHistory(tabType?: string): Promise<void> {
  const params = new URLSearchParams();
  if (tabType) params.set("tab_type", tabType);
  await fetch(`${API_BASE}/api/search/history?${params}`, { method: "DELETE" });
}

export async function getOutreachRecords(page = 1, status?: string): Promise<OutreachRecord[]> {
  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (status) params.set("status", status);
  const res = await fetch(`${API_BASE}/api/outreach/records?${params}`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchLLMHealth(): Promise<LlmHealth> {
  try {
    const res = await fetch(`${API_BASE}/api/health/llm`);
    if (!res.ok) return { status: "disconnected", error: res.statusText };
    return res.json();
  } catch (e) {
    return { status: "disconnected", error: String(e) };
  }
}

// --- Job Presets ---

export async function fetchJobPresets(): Promise<JobPreset[]> {
  try {
    const res = await fetch(`${API_BASE}/api/job-presets`);
    if (!res.ok) return [];
    return res.json();
  } catch { return []; }
}

export async function saveJobPreset(name: string, company: string, role: string, jd: string): Promise<string | null> {
  try {
    const res = await fetch(`${API_BASE}/api/job-presets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, company, role, jd }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return data.id;
  } catch { return null; }
}

export async function updateJobPreset(id: string, name: string, company: string, role: string, jd: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/api/job-presets/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, company, role, jd }),
    });
    return res.ok;
  } catch { return false; }
}

export async function deleteJobPreset(id: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/api/job-presets/${id}`, { method: "DELETE" });
    return res.ok;
  } catch { return false; }
}

export async function deleteAllJobPresets(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/api/job-presets`, { method: "DELETE" });
    return res.ok;
  } catch { return false; }
}

// --- Paper Verify ---

export async function verifyPaperOne(authorId: string, targetCompany = "", targetRole = "", jd = ""): Promise<PaperVerifyResult | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const res = await fetch(`${API_BASE}/api/paper/verify-one`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author_id: authorId, target_company: targetCompany, target_role: targetRole, jd }),
      signal: controller.signal,
    });
    if (!res.ok) return null;
    return res.json();
  } catch { return null; }
  finally { clearTimeout(timer); }
}

export async function verifyPaperBatch(authorIds: string[], targetCompany = "", targetRole = "", jd = ""): Promise<{ status: string; total: number } | null> {
  try {
    const res = await fetch(`${API_BASE}/api/paper/verify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author_ids: authorIds, target_company: targetCompany, target_role: targetRole, jd }),
    });
    if (!res.ok) return null;
    return res.json();
  } catch { return null; }
}

// --- GitHub Verify (Sync) ---

export async function verifyGithubOneSync(candidateId: string, targetCompany: string = "", targetRole: string = "", jd: string = ""): Promise<VerifyResult | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const res = await fetch(`${API_BASE}/api/github/verify-one`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ candidate_id: candidateId, target_company: targetCompany, target_role: targetRole, jd }),
      signal: controller.signal,
    });
    if (!res.ok) return null;
    return res.json();
  } catch { return null; }
  finally { clearTimeout(timer); }
}
