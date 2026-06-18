"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import SearchBar from "@/components/SearchBar";
import CandidateCard from "@/components/CandidateCard";
import ActionBar from "@/components/ActionBar";
import EmailPreview from "@/components/EmailPreview";
import CategorySidebar from "@/components/CategorySidebar";
import SideNav from "@/components/SideNav";
import KeywordConverter from "@/components/KeywordConverter";
import PaperSearchForm from "@/components/PaperSearchForm";
import type { PaperSearchParams } from "@/components/PaperSearchForm";
import GithubCrawlForm from "@/components/GithubCrawlForm";
import type { GithubCrawlParams } from "@/components/GithubCrawlForm";
import { searchCandidates, academicSearch, searchGithubCandidates, triggerGithubCrawl, triggerEmbeddingBackfill, saveSearchHistory, fetchSearchHistory, fetchSearchHistoryDetail, deleteSearchHistory, deleteAllSearchHistory, generateKeywords, saveKeywords, fetchKeywordHistory, generateDrafts, generateDraftsWithJob, sendOutreach, sendOutreachWithJob, getOutreachTask, createJob, fetchCategories, fetchCompanies, fetchCompanyPeople, verifyGithubOneSync, verifyPaperOne } from "@/lib/api";
import LlmStatus from "@/components/LlmStatus";
import JobInfoBar from "@/components/JobInfoBar";
import type { VerifyResult } from "@/lib/types";
import type { Candidate, Draft, OutreachTask, CategoryGroup, GithubCandidate, KeywordResult, KeywordHistoryItem, SearchHistoryItem, PaperVerifyResult } from "@/lib/types";
import GithubCandidateCard from "@/components/GithubCandidateCard";
import CompanySearch from "@/components/CompanySearch";

export default function Home() {
  const [restored, setRestored] = useState(false);
  const initialRestoreDone = useRef(false);
  const [activeView, setActiveView] = useState<"keyword-converter" | "talent-search">("talent-search");
  const [activeTab, setActiveTab] = useState<'local' | 'academic' | 'github' | 'github-legacy' | 'company'>('local');

  const [academicCandidates, setAcademicCandidates] = useState<Candidate[]>([]);
  const [academicPage, setAcademicPage] = useState(1);
  const [academicTotal, setAcademicTotal] = useState(0);
  const [academicLoading, setAcademicLoading] = useState(false);
  const [academicLoadingTime, setAcademicLoadingTime] = useState(0);
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [academicDedupCount, setAcademicDedupCount] = useState(0);

  const getBatchIdsAndSourceRef = useRef<() => { ids: string[]; src: string }>(() => ({ ids: [], src: "papers" }));

  const [localSearchMode, setLocalSearchMode] = useState<'vector' | 'fulltext'>('fulltext');
  const [localKeyword, setLocalKeyword] = useState("");
  const [localCompany, setLocalCompany] = useState("");
  const [localSource, setLocalSource] = useState<'papers' | 'github'>('papers');
  const [localCandidates, setLocalCandidates] = useState<Candidate[]>([]);
  const [localGithubResults, setLocalGithubResults] = useState<GithubCandidate[]>([]);
  const [localPage, setLocalPage] = useState(1);
  const [localTotal, setLocalTotal] = useState(0);
  const [localGithubTotal, setLocalGithubTotal] = useState(0);
  const [localLoading, setLocalLoading] = useState(false);
  const [localLoadingTime, setLocalLoadingTime] = useState(0);

  const [githubResults, setGithubResults] = useState<GithubCandidate[]>([]);
  const [githubTotal, setGithubTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingTime, setLoadingTime] = useState(0);

  const [githubCrawlResults, setGithubCrawlResults] = useState<GithubCandidate[]>([]);
  const [githubCrawlLoading, setGithubCrawlLoading] = useState(false);
  const [githubCrawlLoadingTime, setGithubCrawlLoadingTime] = useState(0);
  const [githubCrawlRepoLogs, setGithubCrawlRepoLogs] = useState<{ repo: string; stars: number; description: string; commits_checked: number; total_commits: number; repo_total_commits?: number; people_found: number; skipped: boolean; skip_reason: string | null }[]>([]);

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [selectedGithub, setSelectedGithub] = useState<Set<string>>(new Set());

  const [targetCompany, setTargetCompany] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [jd, setJd] = useState("");
  const companyRef = useRef(targetCompany);
  const roleRef = useRef(targetRole);
  const jdRef = useRef(jd);
  useEffect(() => { companyRef.current = targetCompany; }, [targetCompany]);
  useEffect(() => { roleRef.current = targetRole; }, [targetRole]);
  useEffect(() => { jdRef.current = jd; }, [jd]);

  const [generating, setGenerating] = useState(false);
  const [generatingTime, setGeneratingTime] = useState(0);
  const [sending, setSending] = useState(false);
  const [verifyingSet, setVerifyingSet] = useState<Set<string>>(new Set());
  const [verifyResults, setVerifyResults] = useState<Map<string, VerifyResult>>(new Map());
  const [drafts, setDrafts] = useState<Map<string, Draft>>(new Map());
  const [resultMsg, setResultMsg] = useState("");
  const [cacheHit, setCacheHit] = useState(false);
  const [emailFilter, setEmailFilter] = useState("any");
  const [verifyFilter, setVerifyFilter] = useState("all");
  const [companyFilter, setCompanyFilter] = useState("");
  const [companyQuery, setCompanyQuery] = useState("");
  const [companySource, setCompanySource] = useState<"all" | "papers" | "github">("all");
  const [companyPapers, setCompanyPapers] = useState<Candidate[]>([]);
  const [companyGithub, setCompanyGithub] = useState<GithubCandidate[]>([]);
  const [companyPapersTotal, setCompanyPapersTotal] = useState(0);
  const [companyGithubTotal, setCompanyGithubTotal] = useState(0);
  const [companyPapersPage, setCompanyPapersPage] = useState(1);
  const [companyGithubPage, setCompanyGithubPage] = useState(1);
  const [companyLoading, setCompanyLoading] = useState(false);
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [paperVerifyingSet, setPaperVerifyingSet] = useState<Set<string>>(new Set());

  const [taskProgress, setTaskProgress] = useState<OutreachTask | null>(null);
  const [categories, setCategories] = useState<CategoryGroup[]>([]);
  const [companies, setCompanies] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedSubCategory, setSelectedSubCategory] = useState<string | null>(null);

  const [githubPage, setGithubPage] = useState(1);
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [_backfilling, _setBackfilling] = useState(false);

  const [historyList, setHistoryList] = useState<KeywordHistoryItem[]>([]);

  const [localHistoryItems, setLocalHistoryItems] = useState<SearchHistoryItem[]>([]);
  const [localSelectedHistoryId, setLocalSelectedHistoryId] = useState(() => {
    try { return localStorage.getItem("local_search_selected_history") || ""; } catch { return ""; }
  });
  const [localShowSave, setLocalShowSave] = useState(false);
  const [localSaveName, setLocalSaveName] = useState("");
  const [localSaveError, setLocalSaveError] = useState("");
  const [localSaving, setLocalSaving] = useState(false);
  const [localConfirmDelete, setLocalConfirmDelete] = useState<string | null>(null);

  const loadLocalHistory = useCallback(() => {
    fetchSearchHistory("local").then(setLocalHistoryItems);
  }, []);

  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const loadingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const genTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const academicTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const localTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const academicQueryRef = useRef<string>("");

  const handleKeywordGenerate = useCallback(async (input: {
    keyword: string;
    company_name?: string;
    job_title?: string;
    job_jd?: string;
    additional_info?: string;
  }): Promise<KeywordResult | null> => {
    try {
      return await generateKeywords(input);
    } catch (err) {
      throw err;
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      const list = await fetchKeywordHistory("admin");
      setHistoryList(list);
    } catch {}
  }, []);

  useEffect(() => { loadHistory(); }, [loadHistory]);

  const handleKeywordSave = useCallback(async (input: {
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
  }) => {
    const result = await saveKeywords(input);
    return { id: result.id };
  }, []);

  useEffect(() => {
    setTargetCompany(localStorage.getItem("tm_company") || "");
    setTargetRole(localStorage.getItem("tm_role") || "");
    setJd(localStorage.getItem("tm_jd") || "");

    // 恢复完整页面状态
    const savedState = localStorage.getItem("tm_page_state");
    if (savedState) {
      try {
        const s = JSON.parse(savedState);
        if (s.activeTab) setActiveTab(s.activeTab);
        if (s.emailFilter) setEmailFilter(s.emailFilter);
        if (s.verifyFilter) setVerifyFilter(s.verifyFilter);
        if (s.selectedCategory) setSelectedCategory(s.selectedCategory);
        if (s.selectedSubCategory) setSelectedSubCategory(s.selectedSubCategory);
        if (s.companyFilter) setCompanyFilter(s.companyFilter);
        if (s.githubPage) setGithubPage(s.githubPage);
        if (s.localSearchMode) setLocalSearchMode(s.localSearchMode);
        if (s.localKeyword !== undefined) setLocalKeyword(s.localKeyword);
        if (s.localSource) setLocalSource(s.localSource);
        if (s.localCompany !== undefined) setLocalCompany(s.localCompany);
        if (s.academic) {
          if (s.academic.candidates) setAcademicCandidates(s.academic.candidates);
          if (s.academic.page) setAcademicPage(s.academic.page);
          if (s.academic.total !== undefined) setAcademicTotal(s.academic.total);
          if (s.academic.dedupCount !== undefined) setAcademicDedupCount(s.academic.dedupCount);
        }
        if (s.local) {
          if (s.local.candidates) setLocalCandidates(s.local.candidates);
          if (s.local.githubResults) setLocalGithubResults(s.local.githubResults);
          if (s.local.page) setLocalPage(s.local.page);
          if (s.local.total !== undefined) setLocalTotal(s.local.total);
          if (s.local.githubTotal !== undefined) setLocalGithubTotal(s.local.githubTotal);
        }
        if (s.github) {
          if (s.github.results) setGithubResults(s.github.results);
          if (s.github.total !== undefined) setGithubTotal(s.github.total);
        }
        if (s.crawl) {
          if (s.crawl.results) setGithubCrawlResults(s.crawl.results);
          if (s.crawl.repoLogs) setGithubCrawlRepoLogs(s.crawl.repoLogs);
        }
        if (s.company) {
          if (s.company.papers) setCompanyPapers(s.company.papers);
          if (s.company.github) setCompanyGithub(s.company.github);
          if (s.company.papersTotal !== undefined) setCompanyPapersTotal(s.company.papersTotal);
          if (s.company.githubTotal !== undefined) setCompanyGithubTotal(s.company.githubTotal);
          if (s.company.papersPage) setCompanyPapersPage(s.company.papersPage);
          if (s.company.githubPage) setCompanyGithubPage(s.company.githubPage);
          if (s.company.source) setCompanySource(s.company.source);
          if (s.company.query !== undefined) setCompanyQuery(s.company.query);
        }
        if (s.selected) setSelected(new Set(s.selected));
        if (s.selectedGithub) setSelectedGithub(new Set(s.selectedGithub));
        if (s.verifyResults) setVerifyResults(new Map(Object.entries(s.verifyResults)));
        if (s.localSelectedHistoryId) setLocalSelectedHistoryId(s.localSelectedHistoryId);
      } catch {}
    }

    fetchCategories().then(setCategories);
    fetchCompanies().then(setCompanies);
    setTimeout(() => {
      initialRestoreDone.current = true;
      setRestored(true);
    }, 0);
  }, []);

  // 持久化页面状态到 localStorage（刷新/关闭后保持）
  useEffect(() => {
    if (!restored) return;
    const state: Record<string, unknown> = {
      activeTab, emailFilter, verifyFilter,
      selectedCategory, selectedSubCategory, companyFilter,
      githubPage, localSearchMode, localKeyword, localSource, localCompany,
    };
    if (academicCandidates.length || academicTotal) {
      state.academic = { candidates: academicCandidates, page: academicPage, total: academicTotal, dedupCount: academicDedupCount };
    }
    if (localCandidates.length || localGithubResults.length || localTotal || localGithubTotal) {
      state.local = { candidates: localCandidates, githubResults: localGithubResults, page: localPage, total: localTotal, githubTotal: localGithubTotal };
    }
    if (githubResults.length || githubTotal) {
      state.github = { results: githubResults, total: githubTotal };
    }
    if (githubCrawlResults.length || githubCrawlRepoLogs.length) {
      state.crawl = { results: githubCrawlResults, repoLogs: githubCrawlRepoLogs };
    }
    if (companyPapers.length || companyGithub.length) {
      state.company = { papers: companyPapers, github: companyGithub, papersTotal: companyPapersTotal, githubTotal: companyGithubTotal, papersPage: companyPapersPage, githubPage: companyGithubPage, source: companySource, query: companyQuery };
    }
    if (selected.size || selectedGithub.size) {
      state.selected = Array.from(selected);
      state.selectedGithub = Array.from(selectedGithub);
    }
    if (verifyResults.size) {
      state.verifyResults = Object.fromEntries(verifyResults);
    }
    if (localSelectedHistoryId) {
      state.localSelectedHistoryId = localSelectedHistoryId;
    }
    try {
      localStorage.setItem("tm_page_state", JSON.stringify(state));
    } catch {}
  }, [
    restored, activeTab, emailFilter, verifyFilter,
    selectedCategory, selectedSubCategory, companyFilter,
    githubPage, localSearchMode, localKeyword, localSource, localCompany,
    academicCandidates, academicPage, academicTotal, academicDedupCount,
    localCandidates, localGithubResults, localPage, localTotal, localGithubTotal,
    githubResults, githubTotal,
    githubCrawlResults, githubCrawlRepoLogs,
    companyPapers, companyGithub, companyPapersTotal, companyGithubTotal,
    companyPapersPage, companyGithubPage, companySource, companyQuery,
    selected, selectedGithub, verifyResults, localSelectedHistoryId,
  ]);

  // 本地搜索历史持久化 + 自动恢复
  useEffect(() => {
    try {
      if (localSelectedHistoryId) localStorage.setItem("local_search_selected_history", localSelectedHistoryId);
      else localStorage.removeItem("local_search_selected_history");
    } catch {}
  }, [localSelectedHistoryId]);

  // 本地搜索 tab 历史记录自动恢复选中
  const localAutoRestored = useRef(false);
  useEffect(() => {
    if (!localSelectedHistoryId || localAutoRestored.current || localHistoryItems.length === 0) return;
    const exists = localHistoryItems.some(h => h.id === localSelectedHistoryId);
    if (!exists) { setLocalSelectedHistoryId(""); return; }
    localAutoRestored.current = true;
    fetchSearchHistoryDetail(localSelectedHistoryId).then(detail => {
      const p = detail.search_params as Record<string, unknown>;
      if (p.keyword) setLocalKeyword(String(p.keyword));
      if (p.company) setLocalCompany(String(p.company));
      if (p.source_type === 'papers' || p.source_type === 'github') setLocalSource(p.source_type as 'papers' | 'github');
    }).catch(() => {});
  }, [localSelectedHistoryId, localHistoryItems]);

  const handleCompanyChange = useCallback((v: string) => {
    setTargetCompany(v);
    localStorage.setItem("tm_company", v);
  }, []);
  const handleRoleChange = useCallback((v: string) => {
    setTargetRole(v);
    localStorage.setItem("tm_role", v);
  }, []);
  const handleJdChange = useCallback((v: string) => {
    setJd(v);
    localStorage.setItem("tm_jd", v);
  }, []);

  useEffect(() => { localStorage.setItem("tm_active_tab", activeTab); }, [activeTab]);
  useEffect(() => { localStorage.setItem("tm_email_filter", emailFilter); }, [emailFilter]);
  useEffect(() => { localStorage.setItem("tm_verify_filter", verifyFilter); }, [verifyFilter]);
  useEffect(() => {
    if (selectedCategory) localStorage.setItem("tm_selected_category", selectedCategory);
    else localStorage.removeItem("tm_selected_category");
  }, [selectedCategory]);
  useEffect(() => {
    if (selectedSubCategory) localStorage.setItem("tm_selected_sub_category", selectedSubCategory);
    else localStorage.removeItem("tm_selected_sub_category");
  }, [selectedSubCategory]);
  useEffect(() => { localStorage.setItem("tm_github_page", String(githubPage)); }, [githubPage]);

  // 学术搜索缓存：刷新/关闭 Tab 后恢复上次搜索结果
  useEffect(() => {
    try {
      const cached = localStorage.getItem("tm_academic_results");
      if (cached) {
        const data = JSON.parse(cached);
        if (data.results && data.results.length > 0) {
          for (const r of data.results) {
            if (r.recent_papers) {
              for (const p of r.recent_papers) {
                if (!p.url && p.title) {
                  p.url = `https://www.semanticscholar.org/search?q=${encodeURIComponent(p.title)}`;
                }
              }
            }
          }
          setAcademicCandidates(data.results);
          setAcademicTotal(data.total);
          setAcademicDedupCount(data.dedup_count || 0);
          setResultMsg(data.msg || `找到 ${data.total} 位学术论文候选人`);
        }
      }
    } catch {}
  }, []);

  const _startGenTimer = useCallback(() => {
    setGeneratingTime(0);
    genTimerRef.current = setInterval(() => setGeneratingTime((t) => t + 1), 1000);
  }, []);

  const _stopGenTimer = useCallback(() => {
    if (genTimerRef.current) clearInterval(genTimerRef.current);
    genTimerRef.current = null;
  }, []);

  const _ensureJob = useCallback(async (company: string, role: string, jdText: string): Promise<string | null> => {
    try {
      const job = await createJob(company, role, jdText);
      return job.id;
    } catch {
      return null;
    }
  }, []);

  function getCurrentSelectedCount(): number {
    if (activeTab === 'github') return selectedGithub.size;
    if (activeTab === 'local' && localSource === 'github') return selectedGithub.size;
    if (activeTab === 'company') {
      if (companySource === 'github') return selectedGithub.size;
      if (companySource === 'papers') return selected.size;
      return selected.size + selectedGithub.size;
    }
    return selected.size;
  }

  function getCurrentListLength(): number {
    if (activeTab === 'academic') return academicCandidates.length;
    if (activeTab === 'local' && localSource === 'papers') return localCandidates.length;
    if (activeTab === 'local' && localSource === 'github') return localGithubResults.length;
    if (activeTab === 'github') return githubResults.length;
    if (activeTab === 'company') {
      if (companySource === 'papers') return companyPapers.length;
      if (companySource === 'github') return companyGithub.length;
      return companyPapers.length + companyGithub.length;
    }
    return 0;
  }

  const handleTabChange = useCallback((tab: 'local' | 'academic' | 'github' | 'github-legacy' | 'company') => {
    setActiveTab(tab);
    setSelected(new Set());
    setSelectedGithub(new Set());
    setDrafts(new Map());
    setPreviewId(null);
    setResultMsg("");
  }, []);

  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const handleBackfill = useCallback(async () => {
    _setBackfilling(true);
    setResultMsg("");
    try {
      const res = await triggerEmbeddingBackfill();
      setResultMsg(res.message);
    } catch (err) {
      setResultMsg(`向量化失败: ${err}`);
    } finally {
      _setBackfilling(false);
    }
  }, []);

  useEffect(() => { loadLocalHistory(); }, [loadLocalHistory]);

  const handleLocalSave = useCallback(async () => {
    const name = localSaveName.trim();
    if (!name) { setLocalSaveError("请输入名称"); return; }
    setLocalSaving(true);
    try {
      const result = await saveSearchHistory({
        record_name: name,
        tab_type: "local",
        search_params: {
          keyword: localKeyword.trim(),
          company: localCompany.trim(),
          source_type: localSource,
        },
      });
      setLocalShowSave(false);
      setLocalSaveName("");
      setLocalSaveError("");
      setLocalSelectedHistoryId(result.id);
      fetchSearchHistory("local").then(setLocalHistoryItems);
    } catch (err) { setLocalSaveError(`保存失败: ${err}`); }
    finally { setLocalSaving(false); }
  }, [localSaveName, localKeyword, localCompany, localSource]);

  const handleLocalNew = useCallback(() => {
    setLocalKeyword("");
    setLocalCompany("");
    setLocalSource("papers");
    setLocalSelectedHistoryId("");
    try { localStorage.removeItem("local_search_selected_history"); } catch {}
  }, []);

  const handleLocalHistorySelect = useCallback(async (id: string) => {
    if (!id) return;
    setLocalSelectedHistoryId(id);
    try {
      const detail = await fetchSearchHistoryDetail(id);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const p = detail.search_params as any;
      if (p.keyword) setLocalKeyword(p.keyword);
      if (p.company) setLocalCompany(p.company);
      if (p.source_type === 'papers' || p.source_type === 'github') setLocalSource(p.source_type);
    } catch {}
  }, []);

  const handleAcademicSearch = useCallback(async (params: PaperSearchParams) => {
    setAcademicLoading(true);
    setAcademicLoadingTime(0);
    setSelected(new Set());
    setResultMsg("");
    setDrafts(new Map());
    setPreviewId(null);
    setAcademicCandidates([]);
    setAcademicPage(1);
    setAcademicTotal(0);
    setAcademicDedupCount(0);
    localStorage.removeItem("tm_academic_results");
    academicQueryRef.current = params.query;
    academicTimerRef.current = setInterval(() => setAcademicLoadingTime((t) => t + 1), 1000);
    try {
      const searchRes = await academicSearch({
        query: params.query,
        max_papers: params.max_papers,
        year_from: params.year_from,
        year_to: params.year_to,
        offset: params.offset,
        fields_of_study: params.fields_of_study,
        filter_chinese: params.filter_chinese,
      });
      setAcademicCandidates(searchRes.results);
      setAcademicTotal(searchRes.total);
      setAcademicDedupCount(searchRes.dedup_count || 0);
      const msg = searchRes.dedup_count
        ? `找到 ${searchRes.total} 位学术论文候选人（去重 ${searchRes.dedup_count} 人）`
        : `找到 ${searchRes.total} 位学术论文候选人`;
      setResultMsg(msg);
      localStorage.setItem("tm_academic_results", JSON.stringify({
        results: searchRes.results,
        total: searchRes.total,
        dedup_count: searchRes.dedup_count || 0,
        msg,
      }));
    } catch (err) {
      setResultMsg(`学术搜索失败: ${err}`);
    } finally {
      setAcademicLoading(false);
      if (academicTimerRef.current) clearInterval(academicTimerRef.current);
    }
  }, []);

  const handleAcademicPageChange = useCallback(async (page: number) => {
    const query = academicQueryRef.current;
    if (!query) return;
    setAcademicLoading(true);
    setAcademicLoadingTime(0);
    setSelected(new Set());
    setAcademicPage(page);
    academicTimerRef.current = setInterval(() => setAcademicLoadingTime((t) => t + 1), 1000);
    try {
      const searchRes = await searchCandidates(query, page, emailFilter);
      setAcademicCandidates(searchRes.results);
      setAcademicTotal(searchRes.total);
    } catch (err) {
      setResultMsg(`翻页失败: ${err}`);
    } finally {
      setAcademicLoading(false);
      if (academicTimerRef.current) clearInterval(academicTimerRef.current);
    }
  }, [emailFilter]);

  const handleLocalSearch = useCallback(async (page: number = 1) => {
    if (!localKeyword.trim() && !localCompany.trim()) return;
    setLocalLoading(true);
    setLocalLoadingTime(0);
    const loadingTimeout = setTimeout(() => {
      setLocalLoading(false);
      if (localTimerRef.current) clearInterval(localTimerRef.current);
    }, 30000);
    setSelected(new Set());
    setSelectedGithub(new Set());
    setResultMsg("");
    setDrafts(new Map());
    setPreviewId(null);
    setLocalPage(page);
    localTimerRef.current = setInterval(() => setLocalLoadingTime((t) => t + 1), 1000);
    try {
      if (localSource === 'papers') {
        const data = await searchCandidates(
          localKeyword.trim(),
          page, "any",
          undefined, undefined,
          localCompany.trim() || undefined,
          true,
          localSearchMode,
        );
        setLocalCandidates(data.results);
        setLocalTotal(data.total);
        setCacheHit(data._cache_hit || false);
        setResultMsg(`找到 ${data.total} 位论文候选人`);
      } else {
        const data = await searchGithubCandidates({
          query: localKeyword.trim(),
          page, page_size: 20,
          email_filter: "any",
          company: localCompany.trim() || null,
          use_candidate_vectors: localSearchMode === 'vector',
        });
        setLocalGithubResults(data.results);
        setLocalGithubTotal(data.total);
        setCacheHit(data._cache_hit || false);
        setResultMsg(`找到 ${data.total} 位 GitHub 候选人`);
      }
    } catch (err) {
      setResultMsg(`搜索失败: ${err}`);
    } finally {
      clearTimeout(loadingTimeout);
      setLocalLoading(false);
      if (localTimerRef.current) clearInterval(localTimerRef.current);
    }
  }, [localKeyword, localCompany, localSource, localSearchMode]);

  const handleSearchByCategory = useCallback(async (cat: string | null, sub: string | null, page: number) => {
    setLoading(true);
    setLoadingTime(0);
    loadingTimerRef.current = setInterval(() => setLoadingTime((t) => t + 1), 1000);
    try {
        const data = await searchGithubCandidates({ query: "", page, page_size: 30, email_filter: emailFilter, verify_filter: verifyFilter, company: companyFilter || null, sub_category: sub || null });
        setGithubResults(data.results);
        setGithubTotal(data.total);
        setCacheHit(data._cache_hit || false);
        const label = sub || cat || '全部';
        setResultMsg(`找到 ${data.total} 位 GitHub 候选人（${label}）`);
    } catch (err) {
      setResultMsg(`搜索失败: ${err}`);
    } finally {
      setLoading(false);
      if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
    }
  }, [emailFilter, verifyFilter, companyFilter]);

  const handleCompanySearch = useCallback(async (company: string, source: "all" | "papers" | "github") => {
    if (!company.trim()) return;
    setCompanyLoading(true);
    setResultMsg("");
    setDrafts(new Map());
    setPreviewId(null);
    setSelected(new Set());
    setSelectedGithub(new Set());
    try {
      const data = await fetchCompanyPeople(company, source, 1, 20);
      setCompanyPapers(data.papers);
      setCompanyGithub(data.github);
      setCompanyPapersTotal(data.papers_total);
      setCompanyGithubTotal(data.github_total);
      const parts: string[] = [];
      if (data.papers_total > 0) parts.push(`论文 ${data.papers_total} 人`);
      if (data.github_total > 0) parts.push(`GitHub ${data.github_total} 人`);
      setResultMsg(`${company} — ${parts.join("，")}`);
    } catch (err) {
      setResultMsg(`搜索失败: ${err}`);
    } finally {
      setCompanyLoading(false);
    }
  }, []);

  const handleCompanySelect = useCallback((company: string) => {
    setCompanyQuery(company);
    setCompanyPapersPage(1);
    setCompanyGithubPage(1);
    handleCompanySearch(company, companySource);
  }, [companySource, handleCompanySearch]);

  const handleCompanySourceChange = useCallback((source: "all" | "papers" | "github") => {
    setCompanySource(source);
    if (!companyQuery.trim()) return;
    setCompanyPapersPage(1);
    setCompanyGithubPage(1);
    handleCompanySearch(companyQuery, source);
  }, [companyQuery, handleCompanySearch]);

  const handleCompanyPapersPageChange = useCallback(async (page: number) => {
    if (!companyQuery.trim()) return;
    setCompanyPapersPage(page);
    setCompanyLoading(true);
    try {
      const data = await fetchCompanyPeople(companyQuery, "papers", page, 20);
      setCompanyPapers(data.papers);
      setCompanyPapersTotal(data.papers_total);
    } catch {
      setResultMsg("翻页失败");
    } finally {
      setCompanyLoading(false);
    }
  }, [companyQuery]);

  const handleCompanyGithubPageChange = useCallback(async (page: number) => {
    if (!companyQuery.trim()) return;
    setCompanyGithubPage(page);
    setCompanyLoading(true);
    try {
      const data = await fetchCompanyPeople(companyQuery, "github", page, 20);
      setCompanyGithub(data.github);
      setCompanyGithubTotal(data.github_total);
    } catch {
      setResultMsg("翻页失败");
    } finally {
      setCompanyLoading(false);
    }
  }, [companyQuery]);

  const handleCategorySelect = useCallback((cat: string | null, sub: string | null) => {
    setSelectedCategory(cat);
    setSelectedSubCategory(sub);
    setGithubResults([]);
    setSelected(new Set());
    setDrafts(new Map());
    setPreviewId(null);
    setResultMsg("");
    if (cat) {
      handleSearchByCategory(cat, sub, 1);
    }
  }, [handleSearchByCategory]);

  const handleGithubPrevPage = useCallback(() => {
    if (githubPage <= 1) return;
    const newPage = githubPage - 1;
    setGithubPage(newPage);
    handleSearchByCategory(selectedCategory, selectedSubCategory, newPage);
  }, [githubPage, selectedCategory, selectedSubCategory, handleSearchByCategory]);

  const handleGithubNextPage = useCallback(() => {
    const newPage = githubPage + 1;
    setGithubPage(newPage);
    handleSearchByCategory(selectedCategory, selectedSubCategory, newPage);
  }, [githubPage, selectedCategory, selectedSubCategory, handleSearchByCategory]);

  const handleSearch = useCallback(async (query: string) => {
    setLoading(true);
    setLoadingTime(0);
    setSelected(new Set());
    setResultMsg("");
    setDrafts(new Map());
    setPreviewId(null);
    setTaskProgress(null);
    _stopGenTimer();
    loadingTimerRef.current = setInterval(() => setLoadingTime((t) => t + 1), 1000);
    try {
      if (activeTab === 'github') {
        setGithubPage(1);
        const data = await searchGithubCandidates({ query, page: 1, page_size: 30, email_filter: emailFilter, verify_filter: verifyFilter, company: companyFilter || null });
        setGithubResults(data.results);
        setGithubTotal(data.total);
        setCacheHit(data._cache_hit || false);
        setResultMsg(`找到 ${data.total} 位 GitHub 候选人`);
      }
    } catch (err) {
      setResultMsg(`搜索失败: ${err}`);
    } finally {
      setLoading(false);
      if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
    }
  }, [emailFilter, verifyFilter, companyFilter, _stopGenTimer, activeTab]);

  const handleGithubCrawl = useCallback(async (params: GithubCrawlParams) => {
    setGithubCrawlLoading(true);
    setGithubCrawlLoadingTime(0);
    setResultMsg("");
    setGithubCrawlResults([]);
    setGithubCrawlRepoLogs([]);
    setSelectedGithub(new Set());
    setDrafts(new Map());
    setPreviewId(null);
    loadingTimerRef.current = setInterval(() => setGithubCrawlLoadingTime((t) => t + 1), 1000);
    try {
      const data = await triggerGithubCrawl(params);
      setGithubCrawlResults(data.results);
      setGithubCrawlRepoLogs(data.repo_logs || []);
      const msg = data.dedup_count > 0
        ? `找到 ${data.people_found} 位新 GitHub 候选人（去重 ${data.dedup_count} 人）`
        : `找到 ${data.people_found} 位新 GitHub 候选人`;
      setResultMsg(msg);
    } catch (err) {
      setResultMsg(`爬取失败: ${err}`);
    } finally {
      setGithubCrawlLoading(false);
      if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
    }
  }, []);

  const toggleCandidate = useCallback((id: string) => {
    const isGithubTarget = activeTab === 'github' || (activeTab === 'local' && localSource === 'github');
    if (isGithubTarget) {
      setSelectedGithub((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id); else next.add(id);
        return next;
      });
    } else {
      setSelected((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id);
        else next.add(id);
        return next;
      });
    }
  }, [activeTab, localSource]);

  const _addDrafts = useCallback((newDrafts: Draft[]) => {
    setDrafts((prev) => {
      const next = new Map(prev);
      for (const d of newDrafts) next.set(d.candidate_id, d);
      return next;
    });
    if (newDrafts.length > 0) setPreviewId(newDrafts[0].candidate_id);
  }, []);

  const handleGenerateOne = useCallback(async (cid: string) => {
    setGenerating(true);
    _startGenTimer();
    try {
      const company = targetCompany || "Unknown";
      const role = targetRole || "Researcher";
      const isGithubTab = activeTab === 'github' || (activeTab === 'local' && localSource === 'github');
      const isCompanyGithub = activeTab === 'company' && companySource === 'github';
      const isCompanyAllGithub = activeTab === 'company' && companySource === 'all' && selectedGithub.has(cid);
      const src = isGithubTab || isCompanyGithub || isCompanyAllGithub ? "github" : "papers";
      const jobId = await _ensureJob(company, role, jd);
      const result = jobId
        ? await generateDraftsWithJob([cid], company, role, jobId, jd, "", src)
        : await generateDrafts([cid], company, role, jd, "", src);
      _addDrafts(result.drafts);
    } catch (err) {
      setResultMsg(`生成失败: ${err}`);
    } finally {
      setGenerating(false);
      _stopGenTimer();
    }
  }, [targetCompany, targetRole, jd, _addDrafts, _startGenTimer, _stopGenTimer, _ensureJob, activeTab, localSource, companySource, selectedGithub]);

  getBatchIdsAndSourceRef.current = () => {
    if (activeTab === 'company') {
      if (companySource === 'github') return { ids: Array.from(selectedGithub), src: 'github' };
      if (companySource === 'papers') return { ids: Array.from(selected), src: 'papers' };
      if (selectedGithub.size > 0 && selected.size === 0) return { ids: Array.from(selectedGithub), src: 'github' };
      return { ids: Array.from(selected), src: 'papers' };
    }
    const isGithub = activeTab === 'github' || (activeTab === 'local' && localSource === 'github');
    return {
      ids: isGithub ? Array.from(selectedGithub) : Array.from(selected),
      src: isGithub ? 'github' : 'papers',
    };
  };

  const handleGenerateBatch = useCallback(async () => {
    setGenerating(true);
    _startGenTimer();
    try {
      const { ids, src } = getBatchIdsAndSourceRef.current();
      const company = targetCompany || "Unknown";
      const role = targetRole || "Researcher";
      const jobId = await _ensureJob(company, role, jd);
      const result = jobId
        ? await generateDraftsWithJob(ids, company, role, jobId, jd, "", src)
        : await generateDrafts(ids, company, role, jd, "", src);
      _addDrafts(result.drafts);
      setResultMsg(`已生成 ${result.drafts.length} 封邮件`);
    } catch (err) {
      setResultMsg(`生成失败: ${err}`);
    } finally {
      setGenerating(false);
      _stopGenTimer();
    }
  }, [targetCompany, targetRole, jd, _addDrafts, _startGenTimer, _stopGenTimer, _ensureJob]);

  const handleSendOne = useCallback(async (cid: string) => {
    setSending(true);
    setResultMsg("");
    setTaskProgress(null);
    _stopGenTimer();
    try {
      const company = targetCompany || "Unknown";
      const role = targetRole || "Researcher";
      const isGithubTab = activeTab === 'github' || (activeTab === 'local' && localSource === 'github');
      const isCompanyGithub = activeTab === 'company' && companySource === 'github';
      const isCompanyAllGithub = activeTab === 'company' && companySource === 'all' && selectedGithub.has(cid);
      const src = isGithubTab || isCompanyGithub || isCompanyAllGithub ? "github" : "papers";
      const jobId = await _ensureJob(company, role, jd);
      const task = jobId
        ? await sendOutreachWithJob([cid], company, role, jobId, jd, "", src)
        : await sendOutreach([cid], company, role, jd, "", src);
      setTaskProgress(task);
      pollingRef.current = setInterval(async () => {
        const updated = await getOutreachTask(task.task_id);
        setTaskProgress(updated);
        if (updated.status === "completed" || updated.status === "failed") {
          if (pollingRef.current) clearInterval(pollingRef.current);
          setResultMsg(`发送完成: ${updated.sent} 成功, ${updated.failed} 失败`);
        }
      }, 2000);
    } catch (err) {
      setResultMsg(`发送失败: ${err}`);
    } finally {
      setSending(false);
    }
  }, [targetCompany, targetRole, jd, _stopGenTimer, _ensureJob, activeTab, localSource, companySource, selectedGithub]);

  const handleSendBatch = useCallback(async () => {
    setSending(true);
    setResultMsg("");
    setTaskProgress(null);
    _stopGenTimer();
    try {
      const { ids, src } = getBatchIdsAndSourceRef.current();
      const company = targetCompany || "Unknown";
      const role = targetRole || "Researcher";
      const jobId = await _ensureJob(company, role, jd);
      const task = jobId
        ? await sendOutreachWithJob(ids, company, role, jobId, jd, "", src)
        : await sendOutreach(ids, company, role, jd, "", src);
      setTaskProgress(task);
      pollingRef.current = setInterval(async () => {
        const updated = await getOutreachTask(task.task_id);
        setTaskProgress(updated);
        if (updated.status === "completed" || updated.status === "failed") {
          if (pollingRef.current) clearInterval(pollingRef.current);
          setResultMsg(`发送完成: ${updated.sent} 成功, ${updated.failed} 失败`);
        }
      }, 2000);
    } catch (err) {
      setResultMsg(`发送失败: ${err}`);
    } finally {
      setSending(false);
    }
  }, [targetCompany, targetRole, jd, _stopGenTimer, _ensureJob]);

  const _updatePaperSingle = (c: Candidate, data: PaperVerifyResult): Candidate => ({
    ...c,
    llm_verified: data.verified,
    llm_score: data.score,
    llm_evaluation: data.evaluation || "",
    llm_match_reason: data.match_reason || "",
    skill_tags: { cn: data.cn_tags || [], en: data.en_tags || [] },
  });

  const _updatePaperVerify = useCallback((cid: string, data: PaperVerifyResult) => {
    setAcademicCandidates((prev) => {
      const updated = Array.isArray(prev) ? prev.map((c) => c.id === cid ? _updatePaperSingle(c, data) : c) : prev;
      try {
        const cached = localStorage.getItem("tm_academic_results");
        if (cached) {
          const obj = JSON.parse(cached);
          if (obj.results && Array.isArray(prev)) {
            obj.results = updated;
            localStorage.setItem("tm_academic_results", JSON.stringify(obj));
          }
        }
      } catch {}
      return updated;
    });
    setLocalCandidates((prev) =>
      Array.isArray(prev) ? prev.map((c) => c.id === cid ? _updatePaperSingle(c, data) : c) : prev
    );
  }, []);

  const handlePaperVerify = async (candidateId: string) => {
    setPaperVerifyingSet((prev) => new Set(prev).add(candidateId));
    const data = await verifyPaperOne(candidateId, targetCompany || "", targetRole || "", jd || "");
    if (!data) {
      setResultMsg("❌ 验证失败，请检查后端服务是否运行");
    } else {
      _updatePaperVerify(candidateId, data);
      setResultMsg(`✅ ${data.verified ? "通过" : "未通过"} · 匹配度 ${data.score ?? "?"}/100`);
    }
    setPaperVerifyingSet((prev) => {
      const next = new Set(prev);
      next.delete(candidateId);
      return next;
    });
  };

  const handlePaperBatchVerify = useCallback(async () => {
    const ids = Array.from(selected);
    if (ids.length === 0) { setResultMsg("请先选择候选人"); return; }
    setResultMsg("");
    let done = 0;
    for (const cid of ids) {
      setPaperVerifyingSet((prev) => new Set(prev).add(cid));
      const data = await verifyPaperOne(cid, targetCompany || "", targetRole || "", jd || "");
      if (data) {
        done++;
        _updatePaperVerify(cid, data);
      }
      setPaperVerifyingSet((prev) => {
        const next = new Set(prev);
        next.delete(cid);
        return next;
      });
    }
    setResultMsg(`✅ 验证完成：${done}/${ids.length} 成功`);
    setSelected(new Set());
  }, [selected, targetCompany, targetRole, jd, _updatePaperVerify]);

  const handleVerifyOne = useCallback(async (cid: string) => {
    const company = companyRef.current || localStorage.getItem("tm_company") || "";
    const role = roleRef.current || localStorage.getItem("tm_role") || "";
    const jdVal = jdRef.current || localStorage.getItem("tm_jd") || "";
    setVerifyingSet((prev) => new Set(prev).add(cid));
    setVerifyResults((prev) => {
      const next = new Map(prev);
      next.delete(cid);
      return next;
    });
    try {
      const result = await verifyGithubOneSync(cid, company, role, jdVal);
      if (result) {
        setVerifyResults((prev) => new Map(prev).set(cid, result));
        const updateFields = {
          llm_verified: result.verified,
          llm_score: result.score ?? null,
          llm_evaluation: result.evaluation || "",
          llm_match_reason: result.match_reason || "",
          skill_tags: result.cn_tags ? { cn: result.cn_tags, en: result.en_tags || [] } : undefined,
        };
        setGithubCrawlResults((prev) => prev.map(c => c.id === cid ? { ...c, ...updateFields } : c));
        setGithubResults((prev) => prev.map(c => c.id === cid ? { ...c, ...updateFields } : c));
        setLocalGithubResults((prev) => prev.map(c => c.id === cid ? { ...c, ...updateFields } : c));
      } else {
        setResultMsg(`❌ ${cid.slice(0, 8)} 验证失败`);
      }
    } catch {
      setResultMsg(`❌ ${cid.slice(0, 8)} 验证请求失败`);
    } finally {
      setVerifyingSet((prev) => {
        const next = new Set(prev);
        next.delete(cid);
        return next;
      });
    }
  }, [targetCompany, targetRole, jd]);

  const handleVerifyBatch = useCallback(async () => {
    const company = companyRef.current || localStorage.getItem("tm_company") || "";
    const role = roleRef.current || localStorage.getItem("tm_role") || "";
    const jdVal = jdRef.current || localStorage.getItem("tm_jd") || "";
    const ids = Array.from(selectedGithub);
    if (ids.length === 0) { setResultMsg("请先选择候选人"); return; }
    setResultMsg("");
    let done = 0;
    for (const cid of ids) {
      setVerifyingSet((prev) => new Set(prev).add(cid));
      const result = await verifyGithubOneSync(cid, company, role, jdVal);
      if (result) {
        done++;
        setVerifyResults((prev) => new Map(prev).set(cid, result));
      } else {
        setResultMsg(`⚠️ ${cid.slice(0, 8)} 验证失败`);
      }
      setVerifyingSet((prev) => {
        const next = new Set(prev);
        next.delete(cid);
        return next;
      });
    }
    setResultMsg(`✅ 验证完成：${done}/${ids.length} 成功`);
    setSelectedGithub(new Set());
  }, [selectedGithub, targetCompany, targetRole, jd]);

  const handleSendFromPreview = useCallback(async (recordId: string) => {
    const draft = Array.from(drafts.values()).find((d) => d.record_id === recordId);
    if (!draft) return;
    await handleSendOne(draft.candidate_id);
  }, [drafts, handleSendOne]);

  const handleDraftSaved = useCallback(() => {
    setResultMsg("草稿已保存");
  }, []);

  useEffect(() => {
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      if (loadingTimerRef.current) clearInterval(loadingTimerRef.current);
      if (genTimerRef.current) clearInterval(genTimerRef.current);
      if (academicTimerRef.current) clearInterval(academicTimerRef.current);
      if (localTimerRef.current) clearInterval(localTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!initialRestoreDone.current) return;
    if (activeTab === 'github' && selectedCategory) {
      handleSearchByCategory(selectedCategory, selectedSubCategory, githubPage);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, selectedCategory, selectedSubCategory]);

  useEffect(() => {
    if (!initialRestoreDone.current) return;
    const timer = setTimeout(() => {
      if (activeTab === 'github' && selectedCategory) {
        handleSearchByCategory(selectedCategory, selectedSubCategory, githubPage);
      }
    }, 500);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [emailFilter, verifyFilter, companyFilter, activeTab, selectedCategory]);

  const currentDraft = previewId ? drafts.get(previewId) ?? null : null;

  if (!restored) {
    return (
      <main className="min-h-screen bg-gray-50">
        <div className="mx-auto max-w-7xl px-4 py-6">
          <div className="mb-6">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-gray-900">TalentMap</h1>
                <p className="text-gray-600 mt-1">AI 高端人才寻访工具</p>
              </div>
              <LlmStatus />
            </div>
          </div>
          <div className="flex items-center gap-2 text-sm text-blue-600">
            <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            恢复中...
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-gray-50">
      <div className="mx-auto max-w-7xl px-4 py-6">
        <div className="mb-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">TalentMap</h1>
              <p className="text-gray-600 mt-1">AI 高端人才寻访工具</p>
            </div>
            <LlmStatus />
          </div>
        </div>

        <div className="flex gap-6">
          <SideNav activeView={activeView} onViewChange={setActiveView} />

          <div className="flex-1 min-w-0">
            {activeView === "keyword-converter" ? (
              <KeywordConverter
                onGenerate={handleKeywordGenerate}
                onSave={handleKeywordSave}
                historyList={historyList}
                onRefreshHistory={loadHistory}
              />
            ) : (
              <>
                <JobInfoBar
                  targetCompany={targetCompany}
                  targetRole={targetRole}
                  jd={jd}
                  onCompanyChange={handleCompanyChange}
                  onRoleChange={handleRoleChange}
                  onJdChange={handleJdChange}
                />
                {/* Tab bar at top */}
                <div className="flex items-center gap-4 mb-4 border-b pb-2">
                  <button onClick={() => handleTabChange('local')}
                    className={`px-3 py-1 rounded ${activeTab === 'local' ? 'bg-blue-100 text-blue-700 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
                  >本地搜索</button>
                  <button onClick={() => handleTabChange('academic')}
                    className={`px-3 py-1 rounded ${activeTab === 'academic' ? 'bg-blue-100 text-blue-700 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
                  >学术论文搜索</button>
                  <button onClick={() => handleTabChange('github')}
                    className={`px-3 py-1 rounded ${activeTab === 'github' ? 'bg-blue-100 text-blue-700 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
                  >GitHub搜索</button>
                  <button onClick={() => handleTabChange('company')}
                    className={`px-3 py-1 rounded ${activeTab === 'company' ? 'bg-blue-100 text-blue-700 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
                  >公司搜索</button>
                  <button onClick={() => handleTabChange('github-legacy')}
                    className={`px-3 py-1 rounded ${activeTab === 'github-legacy' ? 'bg-blue-100 text-blue-700 font-semibold' : 'text-gray-500 hover:text-gray-700'}`}
                  >老搜索方式</button>
                  {/* 全量向量化按钮已隐藏 */}
                </div>

                {/* Academic Tab */}
                <div className={activeTab === 'academic' ? '' : 'hidden'}>
                  <>
                    <PaperSearchForm onSearch={handleAcademicSearch} loading={academicLoading} loadingTime={academicLoadingTime} />
                    <div className="mt-2 flex items-center gap-2">
                      {resultMsg && <p className="text-sm text-blue-600">{resultMsg}</p>}
                      {cacheHit && <span className="text-xs rounded bg-green-100 text-green-700 px-2 py-0.5">缓存命中 ✅</span>}
                    </div>
                    {generating && <p className="mt-2 text-sm text-yellow-600">模型生成中...（已等待 {generatingTime}s，预计 20-40 秒）</p>}
                    {taskProgress && (
                      <div className="mt-2 rounded-lg bg-yellow-50 p-3 text-sm">
                        发送进度: {taskProgress.sent}/{taskProgress.total} 成功, {taskProgress.failed} 失败 ({taskProgress.status})
                      </div>
                    )}

                    {(academicCandidates.length > 0 || academicLoading) && (
                      <>
                        <label className="mt-4 flex items-center gap-2 text-sm text-gray-600">
                          <select value={emailFilter} onChange={(e) => setEmailFilter(e.target.value)}
                            className="rounded border border-gray-300 px-2 py-1 text-sm"
                          >
                            <option value="any">有邮箱</option>
                            <option value="verified">已验证邮箱 ✅</option>
                          </select>
                        </label>

                        <div className="bg-gray-50 pb-2 mt-2">
                           <ActionBar
                              selectedCount={selected.size}
                              totalCount={academicCandidates.length}
                              targetCompany={targetCompany}
                              targetRole={targetRole}
                              jd={jd}
                              onTargetCompanyChange={handleCompanyChange}
                              onTargetRoleChange={handleRoleChange}
                              onJdChange={handleJdChange}
                       onClearSelection={() => setSelected(new Set())}
                              onGenerate={handleGenerateBatch}
                              onSend={handleSendBatch}
                              onVerify={handlePaperBatchVerify}
                              verifying={paperVerifyingSet.size > 0}
                              generating={generating}
                              sending={sending}
                              hideJobInputs
                            />
                         </div>

                        {academicCandidates.length > 0 && (
                          <div className="mt-4 flex gap-6">
                            <div className="flex-1 space-y-3 min-w-0">
                              {academicCandidates.map((c) => (
                                <CandidateCard
                                  key={c.id}
                                  candidate={c}
                                  selected={selected.has(c.id)}
                                  onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)}
                                  onGenerate={handleGenerateOne}
                                  onSend={handleSendOne}
                                  generating={generating}
                                  sending={sending}
                                  onVerify={handlePaperVerify}
                                  verifying={paperVerifyingSet.has(c.id)}
                                  />
                                ))}
                              {academicTotal > 20 && (
                                <div className="flex items-center justify-center gap-1 pt-2 pb-1">
                                  <button onClick={() => handleAcademicPageChange(academicPage - 1)} disabled={academicPage <= 1}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >上一页</button>
                                  {Array.from({length: Math.ceil(academicTotal / 20)}, (_, i) => i + 1).map(p => (
                                    <button key={p} onClick={() => handleAcademicPageChange(p)}
                                      className={`rounded px-3 py-1 text-sm border ${academicPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                    >{p}</button>
                                  ))}
                                  <button onClick={() => handleAcademicPageChange(academicPage + 1)} disabled={academicPage * 20 >= academicTotal}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >下一页</button>
                                </div>
                              )}
                            </div>
                            {currentDraft && (
                              <div className="w-96 shrink-0">
                                <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                                  <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                                  <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </>
                    )}
                  </>
                </div>

                {/* Local Tab */}
                <div className={activeTab === 'local' ? '' : 'hidden'}>
                  <>
                    <div className="rounded-lg border border-gray-200 bg-white p-5 space-y-4">
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">关键词</label>
                        <input value={localKeyword} onChange={(e) => setLocalKeyword(e.target.value)}
                          placeholder="输入关键词搜索..."
                          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                        <div className="flex items-center gap-4 mt-2">
                          <label className="flex items-center gap-1.5 cursor-pointer">
                            <input type="radio" name="localSearchMode" checked={localSearchMode === 'fulltext'}
                              onChange={() => setLocalSearchMode('fulltext')} className="accent-blue-600" />
                            <span className="text-xs text-gray-600">关键词搜索 <span className="text-amber-600 font-medium">★推荐</span></span>
                          </label>
                          <label className="flex items-center gap-1.5 cursor-pointer">
                            <input type="radio" name="localSearchMode" checked={localSearchMode === 'vector'}
                              onChange={() => setLocalSearchMode('vector')} className="accent-blue-600" />
                            <span className="text-xs text-gray-600">语义搜索</span>
                          </label>
                        </div>
                        {localSearchMode === 'vector' ? (
                          <p className="mt-1 text-xs text-gray-400">💡 按意思匹配，支持中英文，结果更广。英文搜索更准确，中文关键词可先翻译成英文</p>
                        ) : (
                          <p className="mt-1 text-xs text-gray-400">
                            💡 <code className="bg-gray-100 px-1 rounded">cad algorithm</code> 含任一词&nbsp;
                            <code className="bg-gray-100 px-1 rounded">+cad +algorithm</code> 都出现&nbsp;
                            <code className="bg-gray-100 px-1 rounded">{'\u201Ccad algorithm\u201D'}</code> 精确短语&nbsp;
                            <code className="bg-gray-100 px-1 rounded">{'\u201Cp1\u201D \u201Cp2\u201D'}</code> 两个短语都出现&nbsp;
                            <code className="bg-gray-100 px-1 rounded">{'\u201Cp1\u201D OR \u201Cp2\u201D'}</code> 任一个短语&nbsp;
                            <code className="bg-gray-100 px-1 rounded">-cad</code> 排除
                          </p>
                        )}
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">公司</label>
                        <input value={localCompany} onChange={(e) => setLocalCompany(e.target.value)}
                          placeholder="输入公司名称..."
                          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-sm text-gray-600">搜索来源:</span>
                        <button onClick={() => setLocalSource('papers')}
                          className={`px-3 py-1 rounded text-sm ${localSource === 'papers' ? 'bg-blue-100 text-blue-700 font-semibold' : 'bg-gray-100 text-gray-600'}`}
                        >论文</button>
                        <button onClick={() => setLocalSource('github')}
                          className={`px-3 py-1 rounded text-sm ${localSource === 'github' ? 'bg-blue-100 text-blue-700 font-semibold' : 'bg-gray-100 text-gray-600'}`}
                        >GitHub</button>
                      </div>
                      <div className="flex items-center gap-2">
                        <button onClick={() => handleLocalSearch(1)} disabled={localLoading || (!localKeyword.trim() && !localCompany.trim())}
                          className="rounded-md bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                        >
                          {localLoading ? (
                            <span className="flex items-center justify-center gap-2">
                              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                              </svg>
                              搜索中...（{localLoadingTime}s）
                            </span>
                          ) : "🔍 搜索"}
                        </button>
                        <button type="button" onClick={() => { setLocalShowSave(true); setLocalSaveName(""); setLocalSaveError(""); }}
                          disabled={!localKeyword.trim() && !localCompany.trim()}
                          className="rounded-md border border-gray-300 px-3 py-2.5 text-sm text-gray-600 hover:bg-gray-50 disabled:opacity-50 whitespace-nowrap"
                        >💾 保存</button>
                        <div className="flex items-center gap-1">
                          <button type="button" onClick={handleLocalNew} className="text-gray-500 hover:text-blue-600 text-sm px-1 py-2.5" title="新建空白记录">➕</button>
                          <select value={localSelectedHistoryId} onChange={(e) => handleLocalHistorySelect(e.target.value)}
                            className="rounded-md border border-gray-300 px-2 py-2.5 text-sm focus:outline-none min-w-[180px]"
                          >
                            <option value="">历史</option>
                            {localHistoryItems.map(h => (
                              <option key={h.id} value={h.id}>{h.record_name}</option>
                            ))}
                          </select>
                          {localSelectedHistoryId && (
                            <button onClick={() => setLocalConfirmDelete("single")} className="text-red-400 hover:text-red-600 text-sm px-1 py-2.5" title="删除此记录">✕</button>
                          )}
                          {localHistoryItems.length > 0 && (
                            <button onClick={() => setLocalConfirmDelete("all")} className="text-xs text-red-400 hover:text-red-600 whitespace-nowrap">清空全部</button>
                          )}
                        </div>
                      </div>
                    </div>

                    {localConfirmDelete && (
                      <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
                        <div className="w-80 rounded-lg bg-white p-6 shadow-xl">
                          <h3 className="text-lg font-semibold text-gray-900 mb-2">确认删除</h3>
                          <p className="text-sm text-gray-600 mb-4">
                            {localConfirmDelete === "single" ? "确定删除该搜索历史记录？此操作不可恢复。" : "确定清空全部本地搜索历史记录？此操作不可恢复。"}
                          </p>
                          <div className="flex justify-end gap-2">
                            <button onClick={() => setLocalConfirmDelete(null)}
                              className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
                            >取消</button>
                            <button onClick={async () => {
                              if (localConfirmDelete === "single" && localSelectedHistoryId) {
                                await deleteSearchHistory(localSelectedHistoryId);
                                setLocalSelectedHistoryId("");
                              } else if (localConfirmDelete === "all") {
                                await deleteAllSearchHistory("local");
                              }
                              setLocalConfirmDelete(null);
                              loadLocalHistory();
                            }}
                              className="rounded-md bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
                            >确认删除</button>
                          </div>
                        </div>
                      </div>
                    )}

                    {localShowSave && (
                      <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
                        <div className="w-96 rounded-lg bg-white p-6 shadow-xl">
                          <h3 className="text-lg font-semibold text-gray-900 mb-1">保存搜索记录</h3>
                          <p className="text-sm text-gray-500 mb-4">输入记录名称，方便后续查找</p>
                          <input value={localSaveName} onChange={(e) => { setLocalSaveName(e.target.value); setLocalSaveError(""); }}
                            placeholder="如：Infra 论文候选人"
                            autoFocus
                            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                          />
                          {localSaveError && <p className="mt-2 text-sm text-red-600">{localSaveError}</p>}
                          <div className="mt-4 flex justify-end gap-2">
                            <button onClick={() => setLocalShowSave(false)} disabled={localSaving}
                              className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
                            >取消</button>
                            <button onClick={handleLocalSave} disabled={localSaving}
                              className="rounded-md bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
                            >{localSaving ? "保存中..." : "确认保存"}</button>
                          </div>
                        </div>
                      </div>
                    )}

                    <div className="mt-2 flex items-center gap-2">
                      {resultMsg && <p className="text-sm text-blue-600">{resultMsg}</p>}
                      {cacheHit && <span className="text-xs rounded bg-green-100 text-green-700 px-2 py-0.5">缓存命中 ✅</span>}
                    </div>
                    {generating && <p className="mt-2 text-sm text-yellow-600">模型生成中...（已等待 {generatingTime}s，预计 20-40 秒）</p>}

                    {(localCandidates.length > 0 || localGithubResults.length > 0 || localLoading) && (
                      <>
                        <div className="mt-4 flex items-center gap-2 text-sm text-green-700">
                          📧 仅显示有邮箱的人选
                        </div>

                        <div className="bg-gray-50 pb-2 mt-2">
                          <ActionBar
                            selectedCount={getCurrentSelectedCount()}
                            totalCount={getCurrentListLength()}
                            targetCompany={targetCompany}
                            targetRole={targetRole}
                            jd={jd}
                            onTargetCompanyChange={handleCompanyChange}
                            onTargetRoleChange={handleRoleChange}
                            onJdChange={handleJdChange}
                            onClearSelection={() => {
                              if (localSource === 'github') setSelectedGithub(new Set());
                              else setSelected(new Set());
                            }}
                            onGenerate={handleGenerateBatch}
                            onSend={handleSendBatch}
                            onVerify={localSource === 'github' ? handleVerifyBatch : handlePaperBatchVerify}
                            generating={generating}
                            sending={sending}
                            verifying={localSource === 'github' ? verifyingSet.size > 0 : paperVerifyingSet.size > 0}
                            hideJobInputs
                          />
                        </div>

                        {localSource === 'papers' && localCandidates.length > 0 && (
                          <div className="mt-4 flex gap-6">
                            <div className="flex-1 space-y-3 min-w-0">
                              {localCandidates.map((c) => (
                                <CandidateCard
                                  key={c.id} candidate={c}
                                  selected={selected.has(c.id)} onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne}
                                  generating={generating} sending={sending}
                                  onVerify={handlePaperVerify}
                                  verifying={paperVerifyingSet.has(c.id)}
                                />
                              ))}
                              {localTotal > 20 && (
                                <div className="flex items-center justify-center gap-1 pt-2 pb-1">
                                  <button onClick={() => handleLocalSearch(localPage - 1)} disabled={localPage <= 1}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >上一页</button>
                                  {Array.from({length: Math.ceil(localTotal / 20)}, (_, i) => i + 1).map(p => (
                                    <button key={p} onClick={() => handleLocalSearch(p)}
                                      className={`rounded px-3 py-1 text-sm border ${localPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                    >{p}</button>
                                  ))}
                                  <button onClick={() => handleLocalSearch(localPage + 1)} disabled={localPage * 20 >= localTotal}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >下一页</button>
                                </div>
                              )}
                            </div>
                            {currentDraft && (
                              <div className="w-96 shrink-0">
                                <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                                  <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                                  <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                                </div>
                              </div>
                            )}
                          </div>
                        )}

                        {localSource === 'github' && localGithubResults.length > 0 && (
                          <div className="mt-4 flex gap-6">
                            <div className="flex-1 space-y-3 min-w-0">
                              {localGithubResults.map((c) => (
                                <GithubCandidateCard
                                  key={c.id} candidate={c}
                                  selected={selectedGithub.has(c.id)} onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne}
                                  onVerify={handleVerifyOne} verifyOverride={verifyResults.get(c.id) ?? null} verifyingId={verifyingSet.has(c.id) ? c.id : null}
                                  generating={generating} sending={sending}
                                />
                              ))}
                              {localGithubTotal > 20 && (
                                <div className="flex items-center justify-center gap-1 pt-2 pb-1">
                                  <button onClick={() => handleLocalSearch(localPage - 1)} disabled={localPage <= 1}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >上一页</button>
                                  {Array.from({length: Math.ceil(localGithubTotal / 20)}, (_, i) => i + 1).map(p => (
                                    <button key={p} onClick={() => handleLocalSearch(p)}
                                      className={`rounded px-3 py-1 text-sm border ${localPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                    >{p}</button>
                                  ))}
                                  <button onClick={() => handleLocalSearch(localPage + 1)} disabled={localPage * 20 >= localGithubTotal}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >下一页</button>
                                </div>
                              )}
                            </div>
                            {currentDraft && (
                              <div className="w-96 shrink-0">
                                <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                                  <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                                  <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </>
                    )}
                  </>
                </div>

                {/* GitHub Tab（新爬取） */}
                <div className={activeTab === 'github' ? '' : 'hidden'}>
                  <>
                    <GithubCrawlForm onCrawl={handleGithubCrawl} loading={githubCrawlLoading} loadingTime={githubCrawlLoadingTime} />
                    <div className="mt-2 flex items-center gap-2">
                      {resultMsg && <p className="text-sm text-blue-600">{resultMsg}</p>}
                      {cacheHit && <span className="text-xs rounded bg-green-100 text-green-700 px-2 py-0.5">缓存命中 ✅</span>}
                    </div>
                    {githubCrawlRepoLogs.length > 0 && (
                      <details className="mt-1">
                        <summary className="text-xs text-gray-500 cursor-pointer hover:text-gray-700 select-none">
                          查看遍历详情（处理 {githubCrawlRepoLogs.filter(l => !l.skipped).length} / 跳过 {githubCrawlRepoLogs.filter(l => l.skipped).length} / 共 {githubCrawlRepoLogs.length} 个仓库）
                        </summary>
                        <div className="mt-2 space-y-1 max-h-60 overflow-y-auto text-xs">
                          {githubCrawlRepoLogs.map((log, i) => (
                            <div key={i} className="flex items-center gap-2 p-1 rounded hover:bg-gray-50">
                              <span>{log.skipped ? "⏭️" : "✅"}</span>
                              <span className="font-medium text-gray-700">{log.repo}</span>
                              <span className="text-gray-400">⭐{log.stars}</span>
                              {!log.skipped && (
                                <span className="text-gray-500">| commits: {log.commits_checked} | 累计: {log.total_commits} | 仓库总 commit: {log.repo_total_commits ?? "获取中"} | 找到 {log.people_found} 人</span>
                              )}
                              {log.skipped && <span className="text-gray-400">— {log.skip_reason}</span>}
                              {log.description && (
                                <span className="text-gray-300 line-clamp-2 max-w-[320px]">— {log.description}</span>
                              )}
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                    {generating && <p className="mt-2 text-sm text-yellow-600">模型生成中...（已等待 {generatingTime}s，预计 20-40 秒）</p>}
                    {taskProgress && (
                      <div className="mt-2 rounded-lg bg-yellow-50 p-3 text-sm">
                        发送进度: {taskProgress.sent}/{taskProgress.total} 成功, {taskProgress.failed} 失败 ({taskProgress.status})
                      </div>
                    )}

                    {(githubCrawlResults.length > 0 || githubCrawlLoading) && (
                      <>
                        <label className="mt-4 flex items-center gap-2 text-sm text-gray-600">
                          <select value={emailFilter} onChange={(e) => setEmailFilter(e.target.value)}
                            className="rounded border border-gray-300 px-2 py-1 text-sm"
                          >
                            <option value="any">有邮箱</option>
                            <option value="verified">已验证邮箱 ✅</option>
                          </select>
                          <select value={verifyFilter} onChange={(e) => setVerifyFilter(e.target.value)}
                            className="rounded border border-gray-300 px-2 py-1 text-sm"
                          >
                            <option value="all">全部验证状态</option>
                            <option value="verified">已验证 ✅</option>
                            <option value="unverified">未验证 ❓</option>
                            <option value="rejected">不匹配 ❌</option>
                          </select>
                        </label>

                        <div className="bg-gray-50 pb-2 mt-2">
                          <ActionBar
                            selectedCount={selectedGithub.size}
                            totalCount={githubCrawlResults.length}
                            targetCompany={targetCompany}
                            targetRole={targetRole}
                            jd={jd}
                            onTargetCompanyChange={handleCompanyChange}
                            onTargetRoleChange={handleRoleChange}
                            onJdChange={handleJdChange}
                            onClearSelection={() => setSelectedGithub(new Set())}
                            onGenerate={handleGenerateBatch}
                            onSend={handleSendBatch}
                            onVerify={handleVerifyBatch}
                            generating={generating}
                            sending={sending}
                            verifying={verifyingSet.size > 0}
                            hideJobInputs
                          />
                        </div>

                        {githubCrawlResults.length > 0 && (
                          <div className="mt-4 flex gap-6">
                            <div className="flex-1 space-y-3 min-w-0">
                              {githubCrawlResults.map((c) => (
                                <GithubCandidateCard
                                  key={c.id} candidate={c}
                                  selected={selectedGithub.has(c.id)} onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne} onVerify={handleVerifyOne} verifyOverride={verifyResults.get(c.id) ?? null} verifyingId={verifyingSet.has(c.id) ? c.id : null}
                                  generating={generating} sending={sending}
                                />
                              ))}
                            </div>
                            {currentDraft && (
                              <div className="w-96 shrink-0">
                                <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                                  <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                                  <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                                </div>
                              </div>
                            )}

                          </div>
                        )}
                      </>
                    )}
                  </>
                </div>

                {/* 老搜索方式 */}
                <div className={activeTab === 'github-legacy' ? '' : 'hidden'}>
                  <>
                    <SearchBar onSearch={handleSearch} loading={loading} />
                    <label className="mt-2 flex items-center gap-2 text-sm text-gray-600">
                      <select value={emailFilter} onChange={(e) => setEmailFilter(e.target.value)}
                        className="rounded border border-gray-300 px-2 py-1 text-sm"
                      >
                        <option value="any">有邮箱</option>
                        <option value="verified">已验证邮箱 ✅</option>
                      </select>
                      <select value={verifyFilter} onChange={(e) => setVerifyFilter(e.target.value)}
                        className="rounded border border-gray-300 px-2 py-1 text-sm"
                      >
                        <option value="all">全部验证状态</option>
                        <option value="verified">已验证 ✅</option>
                        <option value="unverified">未验证 ❓</option>
                        <option value="rejected">不匹配 ❌</option>
                      </select>
                      <input list="company-list" placeholder="公司搜索..." value={companyFilter}
                        onChange={(e) => setCompanyFilter(e.target.value)}
                        className="rounded border border-gray-300 px-2 py-1 text-sm w-36"
                      />
                      <datalist id="company-list">
                        <option value="" />
                        {companies.map((c) => <option key={c} value={c} />)}
                      </datalist>
                      {companyFilter && (
                        <button onClick={() => setCompanyFilter("")} className="text-xs text-gray-400 hover:text-red-500 px-1">✕</button>
                      )}
                    </label>
                    {loading && (
                      <div className="mt-2 flex items-center gap-2 text-sm text-blue-600">
                        <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                        </svg>
                        搜索中...（{loadingTime}s）
                      </div>
                    )}
                    {generating && <p className="mt-2 text-sm text-yellow-600">模型生成中...（已等待 {generatingTime}s，预计 20-40 秒）</p>}
                    <div className="mt-2 flex items-center gap-2">
                      {resultMsg && <p className="text-sm text-blue-600">{resultMsg}</p>}
                      {cacheHit && <span className="text-xs rounded bg-green-100 text-green-700 px-2 py-0.5">缓存命中 ✅</span>}
                    </div>
                    {taskProgress && (
                      <div className="mt-2 rounded-lg bg-yellow-50 p-3 text-sm">
                        发送进度: {taskProgress.sent}/{taskProgress.total} 成功, {taskProgress.failed} 失败 ({taskProgress.status})
                      </div>
                    )}

                    <div className="flex gap-6 mt-4">
                      {categories.length > 0 && (
                        <div className="w-56 shrink-0">
                          <div className="sticky top-4 rounded-lg border border-gray-200 bg-white p-3">
                            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">分类筛选</h3>
                            <CategorySidebar
                              categories={categories}
                              selectedCategory={selectedCategory}
                              selectedSubCategory={selectedSubCategory}
                              onSelectCategory={handleCategorySelect}
                              mode="github"
                            />
                          </div>
                        </div>
                      )}

                      <div className="flex-1 min-w-0">
                        <div className="bg-gray-50 pb-2">
                          <ActionBar
                            selectedCount={selectedGithub.size}
                            totalCount={githubResults.length}
                            targetCompany={targetCompany}
                            targetRole={targetRole}
                            jd={jd}
                            onTargetCompanyChange={handleCompanyChange}
                            onTargetRoleChange={handleRoleChange}
                            onJdChange={handleJdChange}
                            onClearSelection={() => setSelectedGithub(new Set())}
                            onGenerate={handleGenerateBatch}
                            onSend={handleSendBatch}
                            onVerify={handleVerifyBatch}
                            generating={generating}
                            sending={sending}
                            verifying={verifyingSet.size > 0}
                            hideJobInputs
                          />
                        </div>




                        {githubResults.length > 0 && (
                          <div className="mt-4 flex gap-6">
                            <div className="flex-1 space-y-3 min-w-0">
                              {githubResults.map((c) => (
                                <GithubCandidateCard
                                  key={c.id} candidate={c}
                                  selected={selectedGithub.has(c.id)} onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne} onVerify={handleVerifyOne} verifyOverride={verifyResults.get(c.id) ?? null} verifyingId={verifyingSet.has(c.id) ? c.id : null}
                                  generating={generating} sending={sending}
                                />
                              ))}
                              {githubTotal > 30 && (
                                <div className="flex items-center justify-center gap-1 pt-2 pb-1">
                                  <button onClick={handleGithubPrevPage} disabled={githubPage <= 1}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >上一页</button>
                                  {Array.from({length: Math.ceil(githubTotal / 30)}, (_, i) => i + 1).map(p => (
                                    <button key={p} onClick={() => { setGithubPage(p); handleSearchByCategory(selectedCategory, selectedSubCategory, p); }}
                                      className={`rounded px-3 py-1 text-sm border ${githubPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                    >{p}</button>
                                  ))}
                                  <button onClick={handleGithubNextPage} disabled={githubPage * 30 >= githubTotal}
                                    className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                                  >下一页</button>
                                </div>
                              )}
                            </div>
                            {currentDraft && (
                              <div className="w-96 shrink-0">
                                <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                                  <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                                  <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </>
                </div>

                {/* Company Tab */}
                <div className={activeTab === 'company' ? '' : 'hidden'}>
                  <div className="rounded-lg border border-gray-200 bg-white p-5 space-y-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">选择公司</label>
                      <CompanySearch selectedCompany={companyQuery} onSelect={handleCompanySelect} />
                    </div>
                    {companyQuery && (
                      <div className="flex items-center gap-3">
                        <span className="text-sm text-gray-600">候选人来源:</span>
                        <button onClick={() => handleCompanySourceChange('all')}
                          className={`px-3 py-1 rounded text-sm ${companySource === 'all' ? 'bg-blue-100 text-blue-700 font-semibold' : 'bg-gray-100 text-gray-600'}`}
                        >全部 {companyPapersTotal > 0 || companyGithubTotal > 0 ? `(${companyPapersTotal + companyGithubTotal})` : ''}</button>
                        <button onClick={() => handleCompanySourceChange('papers')}
                          className={`px-3 py-1 rounded text-sm ${companySource === 'papers' ? 'bg-blue-100 text-blue-700 font-semibold' : 'bg-gray-100 text-gray-600'}`}
                        >会议论文{companyPapersTotal > 0 ? ` (${companyPapersTotal})` : ''}</button>
                        <button onClick={() => handleCompanySourceChange('github')}
                          className={`px-3 py-1 rounded text-sm ${companySource === 'github' ? 'bg-blue-100 text-blue-700 font-semibold' : 'bg-gray-100 text-gray-600'}`}
                        >GitHub{companyGithubTotal > 0 ? ` (${companyGithubTotal})` : ''}</button>
                      </div>
                    )}
                  </div>

                  <div className="mt-2 flex items-center gap-2">
                    {resultMsg && <p className="text-sm text-blue-600">{resultMsg}</p>}
                  </div>
                  {generating && <p className="mt-2 text-sm text-yellow-600">模型生成中...（已等待 {generatingTime}s，预计 20-40 秒）</p>}
                  {taskProgress && (
                    <div className="mt-2 rounded-lg bg-yellow-50 p-3 text-sm">
                      发送进度: {taskProgress.sent}/{taskProgress.total} 成功, {taskProgress.failed} 失败 ({taskProgress.status})
                    </div>
                  )}

                  {(companyPapers.length > 0 || companyGithub.length > 0 || companyLoading) && companySource !== "all" && (
                    <div className="bg-gray-50 pb-2 mt-2">
                      <ActionBar
                        selectedCount={companySource === "github" ? selectedGithub.size : selected.size}
                        totalCount={companySource === "github" ? companyGithub.length : companyPapers.length}
                        targetCompany={targetCompany}
                        targetRole={targetRole}
                        jd={jd}
                        onTargetCompanyChange={handleCompanyChange}
                        onTargetRoleChange={handleRoleChange}
                        onJdChange={handleJdChange}
                        onClearSelection={() => {
                          if (companySource === "github") setSelectedGithub(new Set());
                          else setSelected(new Set());
                        }}
                        onGenerate={handleGenerateBatch}
                        onSend={handleSendBatch}
                        onVerify={companySource === "github" ? handleVerifyBatch : undefined}
                        generating={generating}
                        sending={sending}
                        verifying={verifyingSet.size > 0}
                        hideJobInputs
                      />
                    </div>
                  )}

                  {(companyPapers.length > 0 || companyGithub.length > 0 || companyLoading) && companySource === "all" && (
                    <div className="bg-gray-50 pb-2 mt-2">
                      <ActionBar
                        selectedCount={selectedGithub.size + selected.size}
                        totalCount={companyPapers.length + companyGithub.length}
                        targetCompany={targetCompany}
                        targetRole={targetRole}
                        jd={jd}
                        onTargetCompanyChange={handleCompanyChange}
                        onTargetRoleChange={handleRoleChange}
                        onJdChange={handleJdChange}
                        onClearSelection={() => { setSelected(new Set()); setSelectedGithub(new Set()); }}
                        onGenerate={handleGenerateBatch}
                        onSend={handleSendBatch}
                        onVerify={handleVerifyBatch}
                        generating={generating}
                        sending={sending}
                        verifying={verifyingSet.size > 0}
                        hideJobInputs
                      />
                    </div>
                  )}

                  <div className="mt-4 flex gap-6">
                    <div className="flex-1 min-w-0 space-y-6">
                      {/* Papers section */}
                      {(companySource === "all" || companySource === "papers") && companyPapers.length > 0 && (
                        <div>
                          {companySource === "all" && (
                            <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
                              论文候选人（{companyPapersTotal}）
                            </h3>
                          )}
                          <div className="space-y-3">
                            {companyPapers.map((c) => (
                              <CandidateCard
                                key={c.id} candidate={c}
                                selected={selected.has(c.id)} onToggle={toggleCandidate}
                                hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne}
                                generating={generating} sending={sending}
                              />
                            ))}
                          </div>
                          {companyPapersTotal > 20 && (
                            <div className="flex items-center justify-center gap-1 pt-3 pb-1">
                              <button onClick={() => handleCompanyPapersPageChange(companyPapersPage - 1)} disabled={companyPapersPage <= 1}
                                className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                              >上一页</button>
                              {Array.from({length: Math.ceil(companyPapersTotal / 20)}, (_, i) => i + 1).map(p => (
                                <button key={p} onClick={() => handleCompanyPapersPageChange(p)}
                                  className={`rounded px-3 py-1 text-sm border ${companyPapersPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                >{p}</button>
                              ))}
                              <button onClick={() => handleCompanyPapersPageChange(companyPapersPage + 1)} disabled={companyPapersPage * 20 >= companyPapersTotal}
                                className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                              >下一页</button>
                            </div>
                          )}
                        </div>
                      )}

                      {/* Github section */}
                      {(companySource === "all" || companySource === "github") && companyGithub.length > 0 && (
                        <div>
                          {companySource === "all" && (
                            <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
                              GitHub 候选人（{companyGithubTotal}）
                            </h3>
                          )}
                          <div className="space-y-3">
                            {companyGithub.map((c) => (
                              <GithubCandidateCard
                                  key={c.id} candidate={c}
                                  selected={selectedGithub.has(c.id)} onToggle={toggleCandidate}
                                  hasDraft={drafts.has(c.id)} onGenerate={handleGenerateOne} onSend={handleSendOne} onVerify={handleVerifyOne} verifyOverride={verifyResults.get(c.id) ?? null} verifyingId={verifyingSet.has(c.id) ? c.id : null}
                                  generating={generating} sending={sending}
                                />
                              ))}
                            </div>
                          {companyGithubTotal > 20 && (
                            <div className="flex items-center justify-center gap-1 pt-3 pb-1">
                              <button onClick={() => handleCompanyGithubPageChange(companyGithubPage - 1)} disabled={companyGithubPage <= 1}
                                className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                              >上一页</button>
                              {Array.from({length: Math.ceil(companyGithubTotal / 20)}, (_, i) => i + 1).map(p => (
                                <button key={p} onClick={() => handleCompanyGithubPageChange(p)}
                                  className={`rounded px-3 py-1 text-sm border ${companyGithubPage === p ? 'bg-blue-600 text-white border-blue-600' : 'border-gray-300 text-gray-700 hover:bg-gray-100'}`}
                                >{p}</button>
                              ))}
                              <button onClick={() => handleCompanyGithubPageChange(companyGithubPage + 1)} disabled={companyGithubPage * 20 >= companyGithubTotal}
                                className="rounded border border-gray-300 px-2 py-1 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-30 disabled:cursor-not-allowed"
                              >下一页</button>
                            </div>
                          )}
                        </div>
                      )}

                      {companyQuery && !companyLoading && companyPapers.length === 0 && companyGithub.length === 0 && (
                        <div className="text-center text-gray-400 py-10">
                          <p className="text-lg">😶 该公司暂无匹配人选</p>
                        </div>
                      )}
                    </div>

                    {currentDraft && (
                      <div className="w-96 shrink-0">
                        <div className="sticky top-24 rounded-lg border border-gray-200 bg-white p-4">
                          <h2 className="mb-3 text-sm font-semibold text-gray-500 uppercase tracking-wide">邮件预览</h2>
                          <EmailPreview draft={currentDraft} onSend={handleSendFromPreview} onSave={handleDraftSaved} sending={sending} />
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
