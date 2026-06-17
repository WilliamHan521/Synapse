export interface Candidate {
  id: string;
  name: string;
  affiliation: string;
  email: string;
  topics: string[];
  paper_count: number;
  citation_count: number;
  h_index: number | null;
  has_email: boolean;
  email_status: "available" | "inferred" | "missing";
  email_verified: boolean;
  inferred_company: string;
  // 新增 LLM 验证字段
  llm_verified?: boolean | null;
  llm_score?: number | null;
  llm_evaluation?: string;
  llm_match_reason?: string;
  skill_tags?: { cn?: string[]; en?: string[] };
  recent_papers?: { title: string; year: number; venue: string; url?: string; citation_count?: number; abstract?: string }[];
}

export interface SearchResult {
  total: number;
  results: Candidate[];
  search_mode: "fulltext" | "vector" | "s2_realtime" | "none" | "candidate_vector" | "fulltext_candidate";
  _cache_hit?: boolean;
  dedup_count?: number;
}

export interface AcademicSearchResult {
  total: number;
  results: Candidate[];
  dedup_count: number;
}

export interface Draft {
  record_id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  subject: string;
  body: string;
  status: "draft" | "sent" | "failed";
}

export interface GenerateResult {
  batch_id: string;
  drafts: Draft[];
}

export interface CategoryItem {
  sub_category: string;
  scarcity_score: number;
  paper_count: number;
  github_count: number;
}

export interface CategoryGroup {
  category: string;
  items: CategoryItem[];
}

export interface SendJob {
  id: string;
  company: string;
  role: string;
  jd: string;
  total_sent: number;
  created_at: string;
}

export interface OutreachTask {
  task_id: string;
  status: "processing" | "completed" | "failed";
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
  status: "sent" | "failed" | "bounced" | "draft";
  error_message: string | null;
}

export interface RepoInfo {
  description: string;
  stars: number;
  html_url: string;
  language?: string;
  topics?: string[];
  repo_full_name?: string;
  commit_count?: number;
  recent_commits?: string[];
}

export interface KeywordInput {
  keyword: string;
  company_name?: string;
  job_title?: string;
  job_jd?: string;
  additional_info?: string;
}

export interface KeywordResult {
  general_keywords: string[];
  github_keywords: string[];
  s2_keywords: string[];
  competitor_companies: string[];
}

export interface KeywordSaveInput {
  user_id: string;
  record_name: string;
  keyword: string;
  company_name?: string;
  job_title?: string;
  job_jd?: string;
  additional_info?: string;
  general_keywords: string[];
  github_keywords: string[];
  s2_keywords: string[];
  competitor_companies: string[];
}

export interface KeywordSaveResult {
  id: string;
  record_name: string;
  created_at: string;
}

export interface KeywordHistoryItem {
  id: string;
  record_name: string;
  keyword: string;
  company_name?: string;
  created_at: string;
}

export interface KeywordHistoryDetail {
  id: string;
  user_id: string;
  record_name: string;
  keyword: string;
  company_name?: string;
  job_title?: string;
  job_jd?: string;
  additional_info?: string;
  general_keywords: string[];
  github_keywords: string[];
  s2_keywords: string[];
  competitor_companies: string[];
  created_at: string;
}

export interface SearchHistoryItem {
  id: string;
  record_name: string;
  tab_type: string;
  created_at: string;
}

export interface SearchHistoryDetail {
  id: string;
  user_id: string;
  record_name: string;
  tab_type: string;
  search_params: Record<string, unknown>;
  created_at: string;
}

export interface CrawlResponse {
  status: string;
  message: string;
  estimated_seconds: number;
}

export interface CompanyInfo {
  name: string;
  count: number;
}

export interface CompanyPeopleResult {
  total: number;
  papers_total: number;
  github_total: number;
  papers: Candidate[];
  github: GithubCandidate[];
}

export interface GithubCandidate {
  id: string;
  email: string;
  name: string;
  github_id: number | null;
  github_username: string;
  github_url: string;
  avatar_url: string;
  company: string;
  blog: string;
  location: string;
  bio: string;
  search_query: string;
  search_mode: string;
  repo_names: string[];
  repos: Record<string, RepoInfo>;
  commit_count: number;
  llm_verified: boolean | null;
  llm_evaluation: string;
  llm_match_reason: string;
  llm_score: number | null;
  sub_category: string;
  verified_at: string | null;
  inferred_company: string;
  skill_tags?: { cn?: string[]; en?: string[] };
  followers?: number;
  public_repos?: number;
  hireable?: boolean | null;
  account_created_at?: string | null;
  own_repos?: RepoInfo[];
  contrib_repos?: RepoInfo[];
}

export interface LlmHealth {
  status: "connected" | "disconnected";
  provider?: string;
  model?: string;
  error?: string;
}

export interface JobPreset {
  id: string;
  name: string;
  company: string;
  role: string;
  jd: string;
  created_at: string | null;
}

export interface VerifyResult {
  verified: boolean | null;
  score?: number | null;
  match_reason: string;
  evaluation: string;
  cn_tags?: string[];
  en_tags?: string[];
}

export interface PaperVerifyResult {
  verified: boolean | null;
  score?: number | null;
  match_reason: string;
  evaluation: string;
  cn_tags?: string[];
  en_tags?: string[];
}
