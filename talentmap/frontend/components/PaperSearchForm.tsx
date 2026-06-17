"use client";

import { useState, useCallback, useMemo, useEffect, useRef } from "react";
import { saveSearchHistory, fetchSearchHistory, fetchSearchHistoryDetail, deleteSearchHistory, deleteAllSearchHistory } from "@/lib/api";
import type { SearchHistoryItem } from "@/lib/types";

export interface PaperSearchParams {
  query: string;
  escapedQuery: string;
  source: string;
  max_papers: number;
  year_from: number;
  year_to: number;
  offset: number;
  fields_of_study: string | null;
  skip_embedding: boolean;
  filter_chinese: boolean;
  sub_category: string;
}

interface PaperSearchFormProps {
  onSearch: (params: PaperSearchParams) => void;
  loading: boolean;
  loadingTime: number;
}

const FIELDS_OF_STUDY = [
  { value: "", label: "全部" },
  { value: "Computer Science", label: "Computer Science" },
  { value: "Biology", label: "Biology" },
  { value: "Medicine", label: "Medicine" },
  { value: "Physics", label: "Physics" },
  { value: "Mathematics", label: "Mathematics" },
  { value: "Engineering", label: "Engineering" },
  { value: "Chemistry", label: "Chemistry" },
  { value: "Materials Science", label: "Materials Science" },
  { value: "Psychology", label: "Psychology" },
  { value: "Economics", label: "Economics" },
  { value: "Geology", label: "Geology" },
  { value: "Environmental Science", label: "Environmental Science" },
];

const YEARS = Array.from({ length: 17 }, (_, i) => 2010 + i);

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

const SELECTED_HISTORY_KEY = "paper_search_selected_history";

export default function PaperSearchForm({ onSearch, loading, loadingTime }: PaperSearchFormProps) {
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("s2");
  const [fieldsOfStudy, setFieldsOfStudy] = useState("Computer Science");
  const [skipEmbedding, setSkipEmbedding] = useState("true");
  const [filterChinese, setFilterChinese] = useState("true");
  const [yearFrom, setYearFrom] = useState(2024);
  const [yearTo, setYearTo] = useState(2026);
  const [maxPapers, setMaxPapers] = useState("10");
  const [offset, setOffset] = useState("0");
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveNameError, setSaveNameError] = useState("");
  const [saving, setSaving] = useState(false);
  const [historyItems, setHistoryItems] = useState<SearchHistoryItem[]>([]);
  const [selectedHistoryId, setSelectedHistoryId] = useState(() => {
    try { return localStorage.getItem(SELECTED_HISTORY_KEY) || ""; } catch { return ""; }
  });
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  const loadItems = useCallback(() => {
    fetchSearchHistory("academic").then(items => setHistoryItems(items));
  }, []);

  const escapedQuery = useMemo(() => escapeQuery(query), [query]);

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
    fetchSearchHistoryDetail(selectedHistoryId).then(detail => {
      const p = detail.search_params as Record<string, unknown>;
      if (p.query) setQuery(String(p.query));
      if (p.source) setSource(String(p.source));
      if (p.max_papers) setMaxPapers(String(p.max_papers));
      if (p.year_from) setYearFrom(Number(p.year_from));
      if (p.year_to) setYearTo(Number(p.year_to));
      if (p.offset !== undefined) setOffset(String(p.offset));
      if (p.fields_of_study !== undefined) setFieldsOfStudy(String(p.fields_of_study || ""));
      if (p.skip_embedding !== undefined) setSkipEmbedding(p.skip_embedding ? "true" : "false");
      if (p.filter_chinese !== undefined) setFilterChinese(p.filter_chinese ? "true" : "false");
    }).catch(() => {});
  }, [selectedHistoryId, historyItems]);

  const handleSaveClick = useCallback(() => {
    setSaveName("");
    setSaveNameError("");
    setShowSaveDialog(true);
  }, []);

  const handleSaveConfirm = useCallback(async () => {
    const name = saveName.trim();
    if (!name) {
      setSaveNameError("请输入记录名称");
      return;
    }
    setSaving(true);
    try {
      const result = await saveSearchHistory({
        record_name: name,
        tab_type: "academic",
        search_params: {
          query: query.trim(),
          source,
          max_papers: parseInt(maxPapers, 10) || 10,
          year_from: yearFrom,
          year_to: yearTo,
          offset: parseInt(offset, 10) || 0,
          fields_of_study: fieldsOfStudy || null,
          skip_embedding: skipEmbedding === "true",
          filter_chinese: filterChinese === "true",
        },
      });
      setShowSaveDialog(false);
      setSelectedHistoryId(result.id);
      loadItems();
    } catch (err) {
      setSaveNameError(`保存失败: ${err}`);
    } finally {
      setSaving(false);
    }
  }, [saveName, query, source, maxPapers, yearFrom, yearTo, offset, fieldsOfStudy, skipEmbedding, filterChinese]);

  const handleNew = useCallback(() => {
    setQuery("");
    setSource("s2");
    setFieldsOfStudy("Computer Science");
    setSkipEmbedding("true");
    setFilterChinese("true");
    setYearFrom(2024);
    setYearTo(2026);
    setMaxPapers("10");
    setOffset("0");
    setSelectedHistoryId("");
    try { localStorage.removeItem(SELECTED_HISTORY_KEY); } catch {}
  }, []);

  const handleHistoryChange = useCallback(async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    if (!id) return;
    setSelectedHistoryId(id);
    try {
      const detail = await fetchSearchHistoryDetail(id);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const p = detail.search_params as any;
      if (p.query) setQuery(p.query);
      if (p.source) setSource(p.source);
      if (p.max_papers) setMaxPapers(String(p.max_papers));
      if (p.year_from) setYearFrom(p.year_from);
      if (p.year_to) setYearTo(p.year_to);
      if (p.offset !== undefined) setOffset(String(p.offset));
      if (p.fields_of_study !== undefined) setFieldsOfStudy(p.fields_of_study || "");
      if (p.skip_embedding !== undefined) setSkipEmbedding(p.skip_embedding ? "true" : "false");
      if (p.filter_chinese !== undefined) setFilterChinese(p.filter_chinese ? "true" : "false");
    } catch {}
  }, []);

  const handleSubmit = useCallback((e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    onSearch({
      query: query.trim(),
      escapedQuery: `"${escapedQuery}"`,
      source,
      max_papers: parseInt(maxPapers, 10) || 10,
      year_from: yearFrom,
      year_to: yearTo,
      offset: parseInt(offset, 10) || 0,
      fields_of_study: fieldsOfStudy || null,
      skip_embedding: skipEmbedding === "true",
      filter_chinese: filterChinese === "true",
      sub_category: getSubCategory(),
    });
  }, [query, source, fieldsOfStudy, skipEmbedding, filterChinese, yearFrom, yearTo, maxPapers, offset, escapedQuery, onSearch]);

  return (
    <><form onSubmit={handleSubmit} className="rounded-lg border border-gray-200 bg-white p-5 space-y-4">
      {/* query */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          搜索关键词 <span className="text-red-500">*</span>
        </label>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={'如: geometric kernel CAD kernel solid modeling（空格分隔，隐式 AND）'}
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        {query.trim() && (
          <p className="mt-1 text-xs text-gray-400 break-all">
            {'转义结果: "' + escapedQuery + '"'}
          </p>
        )}
        <details className="mt-1 text-xs text-gray-400">
          <summary className="cursor-pointer hover:text-gray-600">Semantic Scholar 搜索说明（点击展开）</summary>
          <div className="mt-1 pl-2 border-l-2 border-blue-200 space-y-0.5">
            <p>空格分隔的关键词 → 隐式 AND 关系，所有词必须同时出现</p>
            <p><code className="text-blue-700">{'\u201Cphrase\u201D'}</code> 精确短语匹配，提升精度</p>
            <p className="text-gray-400">⚠️ 不支持 AND/OR/NOT/+/|/- 等布尔运算符</p>
          </div>
        </details>
      </div>

      {/* source + fields_of_study */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">数据来源</label>
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="s2">Semantic Scholar (s2)</option>
            <option value="arxiv">arXiv</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">选择论文数据源，推荐使用 Semantic Scholar</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">研究方向</label>
          <select
            value={fieldsOfStudy}
            onChange={(e) => setFieldsOfStudy(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {FIELDS_OF_STUDY.map((f) => (
              <option key={f.value} value={f.value}>{f.label}</option>
            ))}
          </select>
          <p className="mt-0.5 text-xs text-gray-400">选择「全部」则不按研究方向过滤</p>
        </div>
      </div>

      {/* year_from + year_to */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">起始年份</label>
          <select
            value={yearFrom}
            onChange={(e) => setYearFrom(parseInt(e.target.value, 10))}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {YEARS.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <p className="mt-0.5 text-xs text-gray-400">论文发表年份起始</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">结束年份</label>
          <select
            value={yearTo}
            onChange={(e) => setYearTo(parseInt(e.target.value, 10))}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {YEARS.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <p className="mt-0.5 text-xs text-gray-400">论文发表年份截止</p>
        </div>
      </div>

      {/* max_papers + offset */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">最大论文数</label>
          <input
            type="number"
            min={1}
            max={1000}
            value={maxPapers}
            onChange={(e) => setMaxPapers(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">每次爬取的最大论文数量，范围 1-1000</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">偏移量</label>
          <input
            type="number"
            min={0}
            value={offset}
            onChange={(e) => setOffset(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p className="mt-0.5 text-xs text-gray-400">结果偏移量，用于翻页</p>
        </div>
      </div>

      {/* skip_embedding + filter_chinese */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">跳过向量化</label>
          <select
            value={skipEmbedding}
            onChange={(e) => setSkipEmbedding(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="true">是</option>
            <option value="false">否</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">跳过向量化处理，可加快爬取速度</p>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">仅华人作者</label>
          <select
            value={filterChinese}
            onChange={(e) => setFilterChinese(e.target.value)}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="true">是</option>
            <option value="false">否</option>
          </select>
          <p className="mt-0.5 text-xs text-gray-400">仅筛选华人姓名作者</p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="rounded-md bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              搜索中...（已等待 {loadingTime}s）
            </span>
          ) : (
            "🚀 搜索"
          )}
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
    </form>

    {showSaveDialog && (
      <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
        <div className="w-96 rounded-lg bg-white p-6 shadow-xl">
          <h3 className="text-lg font-semibold text-gray-900 mb-1">保存搜索记录</h3>
          <p className="text-sm text-gray-500 mb-4">输入记录名称，方便后续查找</p>
          <input value={saveName} onChange={(e) => { setSaveName(e.target.value); setSaveNameError(""); }}
            placeholder="如：RLHF 论文搜索"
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
              {confirmDelete === "single" ? "确定删除该搜索历史记录？此操作不可恢复。" : "确定清空全部学术搜索历史记录？此操作不可恢复。"}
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
                  await deleteAllSearchHistory("academic");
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
