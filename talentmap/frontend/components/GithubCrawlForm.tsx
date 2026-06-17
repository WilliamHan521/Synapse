"use client";

import { useState, useCallback, useMemo, useEffect, useRef } from "react";
import { saveSearchHistory, updateSearchHistory, fetchSearchHistory, fetchSearchHistoryDetail, deleteSearchHistory, deleteAllSearchHistory } from "@/lib/api";
import type { SearchHistoryItem } from "@/lib/types";

export interface GithubCrawlParams {
  query: string;
  search_mode: string;
  max_people: number;
  max_repos: number;
  max_commits: number;
  min_stars: number;
  commit_since: string | null;
  filter_chinese: boolean;
  skip_searched: boolean;
  auto_verify: boolean;
  sub_category: string;
}

interface GithubCrawlFormProps {
  onCrawl: (params: GithubCrawlParams) => void;
  loading: boolean;
  loadingTime: number;
}

function escapeQuery(input: string): string {
  return input.replace(/"/g, '\\"');
}

function getSubCategory(): string {
  try {
    const saved = localStorage.getItem("kw_converter_last_input");
    if (saved) {
      const parsed = JSON.parse(saved);
      return parsed.keyword?.trim() || "未知";
    }
  } catch {}
  return "未知";
}

const SELECTED_HISTORY_KEY = "github_crawl_selected_history";

export default function GithubCrawlForm({ onCrawl, loading, loadingTime }: GithubCrawlFormProps) {
  const [query, setQuery] = useState("");
  const [searchMode, setSearchMode] = useState("topic");
  const [maxPeople, setMaxPeople] = useState("10");
  const [maxRepos, setMaxRepos] = useState("50");
  const [maxCommits, setMaxCommits] = useState("100");
  const [minStars, setMinStars] = useState("50");
  const [commitSince, setCommitSince] = useState("2024-01-01");
  const [filterChinese, setFilterChinese] = useState("true");
  const [skipSearched, setSkipSearched] = useState("true");
  const [autoVerify, setAutoVerify] = useState("false");
  const escapedQuery = useMemo(() => escapeQuery(query), [query]);
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveNameError, setSaveNameError] = useState("");
  const [saving, setSaving] = useState(false);
  const [historyItems, setHistoryItems] = useState<SearchHistoryItem[]>([]);
  const [selectedHistoryId, setSelectedHistoryId] = useState(() => {
    try { return localStorage.getItem(SELECTED_HISTORY_KEY) || ""; } catch { return ""; }
  });
  const [selectedHistoryName, setSelectedHistoryName] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [saveMsg, setSaveMsg] = useState("");

  const loadItems = useCallback(() => {
    fetchSearchHistory("github-crawl").then(items => setHistoryItems(items));
  }, []);

  useEffect(() => { loadItems(); }, [loadItems]);

  // 持久化 selectedHistoryId
  useEffect(() => {
    try {
      if (selectedHistoryId) localStorage.setItem(SELECTED_HISTORY_KEY, selectedHistoryId);
      else localStorage.removeItem(SELECTED_HISTORY_KEY);
    } catch {}
  }, [selectedHistoryId]);

  // 页面加载时自动恢复上次选中的历史记录
  const autoRestored = useRef(false);
  useEffect(() => {
    if (!selectedHistoryId || autoRestored.current || historyItems.length === 0) return;
    const exists = historyItems.some(h => h.id === selectedHistoryId);
    if (!exists) { setSelectedHistoryId(""); return; }
    autoRestored.current = true;
    const found = historyItems.find(h => h.id === selectedHistoryId);
    if (found) setSelectedHistoryName(found.record_name);
    fetchSearchHistoryDetail(selectedHistoryId).then(detail => {
      const p = detail.search_params as Record<string, unknown>;
      if (p.query) setQuery(String(p.query));
      if (p.search_mode) setSearchMode(String(p.search_mode));
      if (p.max_people) setMaxPeople(String(p.max_people));
      if (p.max_repos) setMaxRepos(String(p.max_repos));
      if (p.max_commits) setMaxCommits(String(p.max_commits));
      if (p.min_stars !== undefined) setMinStars(String(p.min_stars));
      if (p.commit_since !== undefined) setCommitSince(p.commit_since ? String(p.commit_since) : "");
      if (p.filter_chinese !== undefined) setFilterChinese(p.filter_chinese ? "true" : "false");
      if (p.skip_searched !== undefined) setSkipSearched(p.skip_searched ? "true" : "false");
      if (p.auto_verify !== undefined) setAutoVerify(p.auto_verify ? "true" : "false");
    }).catch(() => {});
  }, [selectedHistoryId, historyItems]);

  const handleSaveClick = useCallback(async () => {
    if (selectedHistoryId && selectedHistoryName) {
      setSaving(true);
      try {
        await updateSearchHistory(selectedHistoryId, {
          record_name: selectedHistoryName,
          tab_type: "github-crawl",
          search_params: {
            query: query.trim(),
            search_mode: searchMode,
            max_people: parseInt(maxPeople, 10) || 10,
            max_repos: parseInt(maxRepos, 10) || 50,
            max_commits: parseInt(maxCommits, 10) || 100,
            min_stars: parseInt(minStars, 10) || 50,
            commit_since: commitSince || null,
            filter_chinese: filterChinese === "true",
            skip_searched: skipSearched === "true",
            auto_verify: autoVerify === "true",
          },
        });
        setSaveMsg("保存成功 ✅");
        setTimeout(() => setSaveMsg(""), 3000);
        loadItems();
      } catch (err) {
        setSaveMsg(`保存失败: ${err}`);
        setTimeout(() => setSaveMsg(""), 3000);
      } finally {
        setSaving(false);
      }
    } else {
      setSaveName("");
      setSaveNameError("");
      setShowSaveDialog(true);
    }
  }, [selectedHistoryId, selectedHistoryName, query, searchMode, maxPeople, maxRepos, maxCommits, minStars, commitSince, filterChinese, skipSearched, autoVerify, loadItems]);

  const handleSaveConfirm = useCallback(async () => {
    const name = saveName.trim();
    if (!name) {
      setSaveNameError("请输入记录名称");
      return;
    }
    setSaving(true);
    const payload = {
      record_name: name,
      tab_type: "github-crawl",
      search_params: {
        query: query.trim(),
        search_mode: searchMode,
        max_people: parseInt(maxPeople, 10) || 10,
        max_repos: parseInt(maxRepos, 10) || 50,
        max_commits: parseInt(maxCommits, 10) || 100,
        min_stars: parseInt(minStars, 10) || 50,
        commit_since: commitSince || null,
        filter_chinese: filterChinese === "true",
        skip_searched: skipSearched === "true",
        auto_verify: autoVerify === "true",
      },
    };
    try {
      const result = await saveSearchHistory(payload);
      setShowSaveDialog(false);
      setSelectedHistoryId(result.id);
      setSelectedHistoryName(saveName);
      loadItems();
    } catch (err) {
      setSaveNameError(`保存失败: ${err}`);
    } finally {
      setSaving(false);
    }
  }, [saveName, query, searchMode, maxPeople, maxRepos, maxCommits, minStars, commitSince, filterChinese, skipSearched, autoVerify, loadItems]);

  const handleNew = useCallback(() => {
    setQuery("");
    setSearchMode("topic");
    setMaxPeople("10");
    setMaxRepos("50");
    setMaxCommits("100");
    setMinStars("50");
    setCommitSince("2024-01-01");
    setFilterChinese("true");
    setSkipSearched("true");
    setAutoVerify("false");
    setSelectedHistoryId("");
    setSelectedHistoryName("");
    try { localStorage.removeItem(SELECTED_HISTORY_KEY); } catch {}
  }, []);

  const handleHistoryChange = useCallback(async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    if (!id) {
      setSelectedHistoryId("");
      setSelectedHistoryName("");
      return;
    }
    setSelectedHistoryId(id);
    const found = historyItems.find(h => h.id === id);
    if (found) setSelectedHistoryName(found.record_name);
    try {
      const detail = await fetchSearchHistoryDetail(id);
      const p = detail.search_params as Record<string, unknown>;
      if (p.query) setQuery(String(p.query));
      if (p.search_mode) setSearchMode(String(p.search_mode));
      if (p.max_people) setMaxPeople(String(p.max_people));
      if (p.max_repos) setMaxRepos(String(p.max_repos));
      if (p.max_commits) setMaxCommits(String(p.max_commits));
      if (p.min_stars !== undefined) setMinStars(String(p.min_stars));
      if (p.commit_since !== undefined) setCommitSince(p.commit_since ? String(p.commit_since) : "");
      if (p.filter_chinese !== undefined) setFilterChinese(p.filter_chinese ? "true" : "false");
      if (p.skip_searched !== undefined) setSkipSearched(p.skip_searched ? "true" : "false");
      if (p.auto_verify !== undefined) setAutoVerify(p.auto_verify ? "true" : "false");
    } catch {}
  }, [historyItems]);

  const handleSubmit = useCallback((e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    onCrawl({
      query: query.trim(),
      search_mode: searchMode,
      max_people: parseInt(maxPeople, 10) || 10,
      max_repos: parseInt(maxRepos, 10) || 50,
      max_commits: parseInt(maxCommits, 10) || 100,
      min_stars: parseInt(minStars, 10) || 50,
      commit_since: commitSince || null,
      filter_chinese: filterChinese === "true",
      skip_searched: skipSearched === "true",
      auto_verify: autoVerify === "true",
      sub_category: getSubCategory(),
    });
  }, [query, escapedQuery, searchMode, maxPeople, maxRepos, maxCommits, minStars, commitSince, filterChinese, skipSearched, autoVerify, onCrawl]);

  return (<>
    <form onSubmit={handleSubmit} className="rounded-lg border border-gray-200 bg-white p-5 space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          搜索关键词 <span className="text-red-500">*</span>
        </label>
        <input value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder='如: "megatron-lm" OR "deepspeed" in:readme'
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        {query.trim() && (
          <p className="mt-1 text-xs text-gray-400 break-all">
            {'转义结果: "' + escapedQuery + '"'}
          </p>
        )}
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">搜索模式</label>
          <select value={searchMode} onChange={(e) => setSearchMode(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="topic">topic（全量取）</option>
            <option value="name">name（按人名匹配）</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">搜索方式选择</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">目标人数</label>
          <input type="number" min={1} max={500} value={maxPeople}
            onChange={(e) => setMaxPeople(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">找到 N 个新人就停</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">最大仓库数</label>
          <input type="number" min={1} max={1000} value={maxRepos}
            onChange={(e) => setMaxRepos(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">最多扫多少个仓库</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">每仓 Commit 数</label>
          <input type="number" min={1} max={500} value={maxCommits}
            onChange={(e) => setMaxCommits(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">每个仓库看多少 commit</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">最低 Star 数</label>
          <input type="number" min={0} value={minStars}
            onChange={(e) => setMinStars(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">最低 Star 数过滤</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">起始日期</label>
          <input type="date" value={commitSince}
            onChange={(e) => setCommitSince(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">只取此日期后的 commit，默认 2024-01-01</p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">仅华人</label>
          <select value={filterChinese} onChange={(e) => setFilterChinese(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="true">是</option>
            <option value="false">否</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">仅筛选中文姓名作者</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">跳过已处理仓库</label>
          <select value={skipSearched} onChange={(e) => setSkipSearched(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="true">是</option>
            <option value="false">否</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">自动跳过已处理过的仓库</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">自动验证</label>
          <select value={autoVerify} onChange={(e) => setAutoVerify(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="false">否</option>
            <option value="true">是</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">爬取后自动 LLM 验证</p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button type="submit" disabled={loading || !query.trim()}
          className="rounded-md bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              爬取中...（已等待 {loadingTime}s）
            </span>
          ) : "🚀 开始爬取"}
        </button>
        <button type="button" onClick={handleSaveClick} disabled={!query.trim()}
          className="rounded-md border border-gray-300 px-3 py-2.5 text-sm text-gray-600 hover:bg-gray-50 disabled:opacity-50 whitespace-nowrap"
        >💾 保存</button>
        <div className="flex items-center gap-1">
          <button type="button" onClick={handleNew} className="text-gray-500 hover:text-blue-600 text-sm px-1 py-2.5" title="新建空白记录">➕</button>
          <select value={selectedHistoryId} onChange={handleHistoryChange}
            className="rounded-md border border-gray-300 px-2 py-2.5 text-sm focus:outline-none min-w-[180px]"
          >
            <option value="">历史</option>
            {historyItems.map(h => (
              <option key={h.id} value={h.id}>{h.record_name}</option>
            ))}
          </select>
          {selectedHistoryId && (
            <button onClick={() => setConfirmDelete("single")} className="text-red-400 hover:text-red-600 text-sm px-1 py-2.5" title="删除此记录">✕</button>
          )}
          {historyItems.length > 0 && (
            <button onClick={() => setConfirmDelete("all")} className="text-xs text-red-400 hover:text-red-600 whitespace-nowrap">清空全部</button>
          )}
        </div>
      </div>
      {saveMsg && <p className="text-sm text-green-600">{saveMsg}</p>}
    </form>

    {showSaveDialog && (
      <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
        <div className="w-96 rounded-lg bg-white p-6 shadow-xl">
          <h3 className="text-lg font-semibold text-gray-900 mb-1">保存搜索记录</h3>
          <p className="text-sm text-gray-500 mb-4">输入记录名称，方便后续查找</p>
          <input value={saveName} onChange={(e) => { setSaveName(e.target.value); setSaveNameError(""); }}
            placeholder="如：RLHF GitHub 爬取参数"
            autoFocus
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {saveNameError && <p className="mt-2 text-sm text-red-600">{saveNameError}</p>}
          <div className="mt-4 flex justify-end gap-2">
            <button onClick={() => setShowSaveDialog(false)} disabled={saving}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >取消</button>
            <button onClick={handleSaveConfirm} disabled={saving}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
            >{saving ? "保存中..." : "确认保存"}</button>
          </div>
        </div>
      </div>
    )}

    {confirmDelete && (
      <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
        <div className="w-80 rounded-lg bg-white p-6 shadow-xl">
          <h3 className="text-lg font-semibold text-gray-900 mb-2">确认删除</h3>
          <p className="text-sm text-gray-600 mb-4">
            {confirmDelete === "single" ? "确定删除该搜索历史记录？此操作不可恢复。" : "确定清空全部 GitHub 爬取历史记录？此操作不可恢复。"}
          </p>
          <div className="flex justify-end gap-2">
            <button onClick={() => setConfirmDelete(null)}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >取消</button>
            <button onClick={async () => {
              if (confirmDelete === "single" && selectedHistoryId) {
                await deleteSearchHistory(selectedHistoryId);
                setSelectedHistoryId("");
              } else if (confirmDelete === "all") {
                await deleteAllSearchHistory("github-crawl");
              }
              setConfirmDelete(null);
              loadItems();
            }}
              className="rounded-md bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
            >确认删除</button>
          </div>
        </div>
      </div>
    )}
  </>);
}
