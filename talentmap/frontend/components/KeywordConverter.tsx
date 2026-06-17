"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import type { KeywordResult, KeywordHistoryItem, KeywordHistoryDetail } from "@/lib/types";
import { fetchKeywordHistoryDetail, deleteKeywordHistory, deleteAllKeywordHistory } from "@/lib/api";

interface KeywordConverterProps {
  onGenerate: (input: {
    keyword: string;
    company_name?: string;
    job_title?: string;
    job_jd?: string;
    additional_info?: string;
  }) => Promise<KeywordResult | null>;
  onSave: (input: {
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
  }) => Promise<{ id: string }>;
  historyList: KeywordHistoryItem[];
  onRefreshHistory: () => void;
}

const STORAGE_KEY = "kw_converter_last_input";
const SELECTED_HISTORY_KEY = "kw_converter_selected_history";

export default function KeywordConverter({
  onGenerate,
  onSave,
  historyList,
  onRefreshHistory,
}: KeywordConverterProps) {
  const [keyword, setKeyword] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jobJd, setJobJd] = useState("");
  const [additionalInfo, setAdditionalInfo] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<KeywordResult | null>(null);
  const [toastMsg, setToastMsg] = useState("");
  const [error, setError] = useState("");

  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveNameError, setSaveNameError] = useState("");
  const [saving, setSaving] = useState(false);

  const [selectedHistoryId, setSelectedHistoryId] = useState<string | null>(() => {
    try { return localStorage.getItem(SELECTED_HISTORY_KEY); } catch { return null; }
  });
  const [confirmDelete, setConfirmDelete] = useState<"single" | "all" | null>(null);
  const formRestoring = useRef(false);
  const autoRestored = useRef(false);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        formRestoring.current = true;
        setKeyword(parsed.keyword || "");
        setCompanyName(parsed.company_name || "");
        setJobTitle(parsed.job_title || "");
        setJobJd(parsed.job_jd || "");
        setAdditionalInfo(parsed.additional_info || "");
        setTimeout(() => { formRestoring.current = false; }, 0);
      }
    } catch {}
  }, []);

  const persistForm = useCallback(() => {
    if (formRestoring.current) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        keyword, company_name: companyName, job_title: jobTitle,
        job_jd: jobJd, additional_info: additionalInfo,
      }));
    } catch {}
  }, [keyword, companyName, jobTitle, jobJd, additionalInfo]);

  useEffect(() => { persistForm(); }, [persistForm]);

  // 持久化 selectedHistoryId 到 localStorage
  useEffect(() => {
    try {
      if (selectedHistoryId) localStorage.setItem(SELECTED_HISTORY_KEY, selectedHistoryId);
      else localStorage.removeItem(SELECTED_HISTORY_KEY);
    } catch {}
  }, [selectedHistoryId]);

  // 页面加载时自动恢复上次选中的历史记录
  useEffect(() => {
    if (!selectedHistoryId || autoRestored.current || historyList.length === 0) return;
    const exists = historyList.some(h => h.id === selectedHistoryId);
    if (!exists) { setSelectedHistoryId(null); return; }
    autoRestored.current = true;
    fetchKeywordHistoryDetail(selectedHistoryId).then(detail => {
      formRestoring.current = true;
      setKeyword(detail.keyword || "");
      setCompanyName(detail.company_name || "");
      setJobTitle(detail.job_title || "");
      setJobJd(detail.job_jd || "");
      setAdditionalInfo(detail.additional_info || "");
      setError("");
      const hasKeywords =
        detail.general_keywords?.length > 0 ||
        detail.github_keywords?.length > 0 ||
        detail.s2_keywords?.length > 0 ||
        detail.competitor_companies?.length > 0;
      if (hasKeywords) {
        setResult({
          general_keywords: detail.general_keywords || [],
          github_keywords: detail.github_keywords || [],
          s2_keywords: detail.s2_keywords || [],
          competitor_companies: detail.competitor_companies || [],
        });
      } else {
        setResult(null);
      }
      setTimeout(() => { formRestoring.current = false; }, 0);
    }).catch(() => {});
  }, [selectedHistoryId, historyList]);

  const copyToClipboard = useCallback(async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setToastMsg("已复制到剪贴板");
      setTimeout(() => setToastMsg(""), 2000);
    } catch {
      setToastMsg("复制失败");
      setTimeout(() => setToastMsg(""), 2000);
    }
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!keyword.trim()) {
      setError("请输入核心关键字");
      return;
    }
    setError("");
    setLoading(true);
    setResult(null);
    setSelectedHistoryId(null);
    try {
      const res = await onGenerate({
        keyword: keyword.trim(),
        company_name: companyName.trim() || undefined,
        job_title: jobTitle.trim() || undefined,
        job_jd: jobJd.trim() || undefined,
        additional_info: additionalInfo.trim() || undefined,
      });
      setResult(res);
    } catch (err) {
      setError(`生成失败: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  }, [keyword, companyName, jobTitle, jobJd, additionalInfo, onGenerate]);

  const openSaveDialog = useCallback(() => {
    setSaveName("");
    setSaveNameError("");
    setShowSaveDialog(true);
  }, []);

  const closeSaveDialog = useCallback(() => {
    setShowSaveDialog(false);
    setSaveName("");
    setSaveNameError("");
  }, []);

  const handleSaveConfirm = useCallback(async () => {
    const name = saveName.trim();
    if (!name) {
      setSaveNameError("请输入记录名称");
      return;
    }
    const duplicate = historyList.some((h) => h.record_name === name);
    if (duplicate) {
      setSaveNameError(`⚠️ 记录名称「${name}」已存在，请修改`);
      return;
    }
    setSaving(true);
    try {
      await onSave({
        user_id: "admin",
        record_name: name,
        keyword: keyword.trim(),
        company_name: companyName.trim() || undefined,
        job_title: jobTitle.trim() || undefined,
        job_jd: jobJd.trim() || undefined,
        additional_info: additionalInfo.trim() || undefined,
        general_keywords: result?.general_keywords || [],
        github_keywords: result?.github_keywords || [],
        s2_keywords: result?.s2_keywords || [],
        competitor_companies: result?.competitor_companies || [],
      });
      setToastMsg("✅ 保存成功");
      setTimeout(() => setToastMsg(""), 2000);
      closeSaveDialog();
      onRefreshHistory();
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      if (msg.includes("409") || msg.includes("已存在")) {
        setSaveNameError(`⚠️ 记录名称「${name}」已存在，请修改`);
      } else {
        setSaveNameError(`保存失败: ${msg}`);
      }
    } finally {
      setSaving(false);
    }
  }, [saveName, historyList, keyword, companyName, jobTitle, jobJd, additionalInfo, onSave, closeSaveDialog, onRefreshHistory]);

  const handleNew = useCallback(() => {
    setKeyword("");
    setCompanyName("");
    setJobTitle("");
    setJobJd("");
    setAdditionalInfo("");
    setResult(null);
    setSelectedHistoryId(null);
    setError("");
    try { localStorage.removeItem("kw_converter_selected_history"); } catch {}
  }, []);

  const handleHistoryChange = useCallback(async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value;
    if (!val) return;
    setSelectedHistoryId(val);
    try {
      const detail: KeywordHistoryDetail = await fetchKeywordHistoryDetail(val);
      formRestoring.current = true;
      setKeyword(detail.keyword || "");
      setCompanyName(detail.company_name || "");
      setJobTitle(detail.job_title || "");
      setJobJd(detail.job_jd || "");
      setAdditionalInfo(detail.additional_info || "");
      setError("");
      const hasKeywords =
        detail.general_keywords?.length > 0 ||
        detail.github_keywords?.length > 0 ||
        detail.s2_keywords?.length > 0 ||
        detail.competitor_companies?.length > 0;
      if (hasKeywords) {
        setResult({
          general_keywords: detail.general_keywords || [],
          github_keywords: detail.github_keywords || [],
          s2_keywords: detail.s2_keywords || [],
          competitor_companies: detail.competitor_companies || [],
        });
      } else {
        setResult(null);
      }
      setTimeout(() => { formRestoring.current = false; }, 0);
    } catch {}
  }, []);

  const handleDeleteOne = useCallback(async (id: string) => {
    try {
      await deleteKeywordHistory(id);
      setSelectedHistoryId(null);
      onRefreshHistory();
    } catch { /* ignore */ }
  }, [onRefreshHistory]);

  const handleDeleteAll = useCallback(async () => {
    try {
      await deleteAllKeywordHistory();
      setSelectedHistoryId(null);
      setResult(null);
      onRefreshHistory();
    } catch { /* ignore */ }
  }, [onRefreshHistory]);

  return (
    <div className="space-y-6">
      {/* Header + History dropdown */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">关键词生成</h2>
          <p className="text-sm text-gray-500 mt-1">
            输入搜索需求，自动转化为各平台专用搜索关键词
          </p>
        </div>
        <div className="shrink-0 pt-1">
          <div className="flex items-center justify-between mb-1">
            <label className="text-xs text-gray-400">历史记录</label>
            {historyList.length > 0 && (
              <button onClick={() => setConfirmDelete("all")} className="text-xs text-red-400 hover:text-red-600">清空全部</button>
            )}
          </div>
          <div className="flex items-center gap-1">
            <button type="button" onClick={handleNew} className="text-gray-500 hover:text-blue-600 text-sm px-1" title="新建空白记录">➕</button>
            <select
              value={selectedHistoryId || ""}
              onChange={handleHistoryChange}
              className="rounded-md border border-gray-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 min-w-[160px]"
            >
              <option value="">{historyList.length === 0 ? '暂无历史记录' : '选择历史记录...'}</option>
              {historyList.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.record_name}
                </option>
              ))}
            </select>
            {selectedHistoryId && (
              <button onClick={() => setConfirmDelete("single")} className="text-red-400 hover:text-red-600 text-sm px-1" title="删除此记录">✕</button>
            )}
          </div>
        </div>
      </div>

      {/* Form */}
      <div className="rounded-lg border border-gray-200 bg-white p-5 space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            核心关键字 <span className="text-red-500">*</span>
          </label>
          <input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="如：infra、几何算法、大模型推理..."
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">公司名称</label>
            <input
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="选填"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">职位名称</label>
            <input
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              placeholder="选填"
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">职位 JD</label>
          <textarea
            value={jobJd}
            onChange={(e) => setJobJd(e.target.value)}
            placeholder="选填"
            rows={3}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">附加信息</label>
          <textarea
            value={additionalInfo}
            onChange={(e) => setAdditionalInfo(e.target.value)}
            placeholder="选填"
            rows={2}
            className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <div className="flex items-center gap-3">
          <button
            onClick={handleSubmit}
            disabled={loading}
            className="rounded-md bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? (
              <span className="flex items-center gap-2">
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                生成中...
              </span>
            ) : (
              "🚀 生成关键词"
            )}
          </button>
          <button
            onClick={openSaveDialog}
            disabled={saving}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
          >
            💾 保存
          </button>
        </div>
      </div>

      {/* Toast */}
      {toastMsg && (
        <div className="fixed top-4 right-4 z-50 rounded-lg bg-gray-800 px-4 py-2 text-sm text-white shadow-lg">
          {toastMsg}
        </div>
      )}

      {/* Save Dialog */}
      {showSaveDialog && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
          <div className="w-96 rounded-lg bg-white p-6 shadow-xl">
            <h3 className="text-lg font-semibold text-gray-900 mb-1">保存记录</h3>
            <p className="text-sm text-gray-500 mb-4">输入记录名称，方便后续查找</p>
            <input
              value={saveName}
              onChange={(e) => {
                setSaveName(e.target.value);
                setSaveNameError("");
              }}
              placeholder="如：嘉立创几何算法、字节 infra..."
              autoFocus
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            {saveNameError && <p className="mt-2 text-sm text-red-600">{saveNameError}</p>}
            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={closeSaveDialog}
                disabled={saving}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
              >
                取消
              </button>
              <button
                onClick={handleSaveConfirm}
                disabled={saving}
                className="rounded-md bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {saving ? "保存中..." : "确认保存"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirm Delete Dialog */}
      {confirmDelete && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
          <div className="w-80 rounded-lg bg-white p-6 shadow-xl">
            <h3 className="text-lg font-semibold text-gray-900 mb-2">确认删除</h3>
            <p className="text-sm text-gray-600 mb-4">
              {confirmDelete === "single" ? "确定删除该历史记录？此操作不可恢复。" : "确定清空全部关键词生成历史记录？此操作不可恢复。"}
            </p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setConfirmDelete(null)}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
              >取消</button>
              <button onClick={async () => {
                if (confirmDelete === "single" && selectedHistoryId) await handleDeleteOne(selectedHistoryId);
                else if (confirmDelete === "all") await handleDeleteAll();
                setConfirmDelete(null);
              }}
                className="rounded-md bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
              >确认删除</button>
            </div>
          </div>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="space-y-4">
          <div className="rounded-lg border border-gray-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3 flex items-center gap-2">
              <span>🔍</span> 通用搜索关键字
            </h3>
            <div className="flex flex-wrap gap-2">
              {result.general_keywords.map((kw, i) => (
                <button
                  key={i}
                  onClick={() => copyToClipboard(kw)}
                  className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-3 py-1 text-sm text-blue-700 hover:bg-blue-100 transition-colors group"
                  title="点击复制"
                >
                  {kw}
                  <span className="text-xs opacity-0 group-hover:opacity-100 transition-opacity">📋</span>
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3 flex items-center gap-2">
              <span>💻</span> GitHub 搜索串
            </h3>
            <div className="space-y-2">
              {result.github_keywords.map((kw, i) => (
                <div key={i} className="group flex items-start gap-2">
                  <code className="flex-1 rounded bg-gray-50 px-3 py-2 text-sm font-mono text-gray-800 border border-gray-200 break-all">
                    {kw}
                  </code>
                  <button
                    onClick={() => copyToClipboard(kw)}
                    className="shrink-0 rounded px-2 py-2 text-xs text-gray-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                    title="复制"
                  >
                    📋
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3 flex items-center gap-2">
              <span>📄</span> 论文搜索串
            </h3>
            <div className="space-y-2">
              {result.s2_keywords.map((kw, i) => (
                <div key={i} className="group flex items-start gap-2">
                  <code className="flex-1 rounded bg-gray-50 px-3 py-2 text-sm font-mono text-gray-800 border border-gray-200 break-all">
                    {kw}
                  </code>
                  <button
                    onClick={() => copyToClipboard(kw)}
                    className="shrink-0 rounded px-2 py-2 text-xs text-gray-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                    title="复制"
                  >
                    📋
                  </button>
                </div>
              ))}
            </div>
            <details className="mt-3 text-xs text-gray-500">
              <summary className="cursor-pointer hover:text-gray-700 font-medium">Semantic Scholar 搜索说明</summary>
              <div className="mt-2 space-y-1 pl-2 border-l-2 border-blue-200">
                <p>空格分隔关键词 → 隐式 AND，所有词必须同时出现</p>
                <p><code className="text-blue-700">{'\u201Cphrase\u201D'}</code> 精确短语匹配，提升精度</p>
                <p className="mt-1 text-gray-400">⚠️ S2 API 不支持 AND/OR/NOT/+/|/- 等布尔运算符</p>
              </div>
            </details>
          </div>

          {result.competitor_companies.length > 0 && (
            <div className="rounded-lg border border-gray-200 bg-white p-5">
              <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3 flex items-center gap-2">
                <span>🏢</span> 竞品公司
              </h3>
              <div className="flex flex-wrap gap-2">
                {result.competitor_companies.map((company, i) => (
                  <button
                    key={i}
                    onClick={() => copyToClipboard(company)}
                    className="inline-flex items-center gap-1 rounded-md border border-gray-200 px-3 py-1 text-sm text-gray-700 hover:bg-gray-100 transition-colors group"
                    title="点击复制"
                  >
                    {company}
                    <span className="text-xs opacity-0 group-hover:opacity-100 transition-opacity">📋</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
