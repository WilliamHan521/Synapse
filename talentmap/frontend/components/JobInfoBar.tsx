"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { fetchJobPresets, saveJobPreset, updateJobPreset, deleteJobPreset, deleteAllJobPresets } from "@/lib/api";
import type { JobPreset } from "@/lib/types";

interface JobInfoBarProps {
  targetCompany: string;
  targetRole: string;
  jd: string;
  onCompanyChange: (v: string) => void;
  onRoleChange: (v: string) => void;
  onJdChange: (v: string) => void;
}

export default function JobInfoBar({
  targetCompany, targetRole, jd,
  onCompanyChange, onRoleChange, onJdChange,
}: JobInfoBarProps) {
  const [jdOpen, setJdOpen] = useState(false);
  const [presets, setPresets] = useState<JobPreset[]>([]);
  const [presetsOpen, setPresetsOpen] = useState(false);
  const [currentPresetId, setCurrentPresetId] = useState<string | null>(null);
  const [saveDialog, setSaveDialog] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveError, setSaveError] = useState("");
  const [loading, setLoading] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const loadPresets = useCallback(async () => {
    const list = await fetchJobPresets();
    setPresets(list);
  }, []);

  useEffect(() => { loadPresets(); }, [loadPresets]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setPresetsOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const handleSelectPreset = (p: JobPreset) => {
    setCurrentPresetId(p.id);
    onCompanyChange(p.company);
    onRoleChange(p.role);
    onJdChange(p.jd);
    setPresetsOpen(false);
  };

  const handleNewPreset = () => {
    setCurrentPresetId(null);
    onCompanyChange("");
    onRoleChange("");
    onJdChange("");
    setPresetsOpen(false);
  };

  const handleSave = async () => {
    if (currentPresetId) {
      setLoading(true);
      const ok = await updateJobPreset(
        currentPresetId,
        presets.find((p) => p.id === currentPresetId)?.name || "Unknown",
        targetCompany || "Unknown",
        targetRole || "Unknown",
        jd,
      );
      setLoading(false);
      if (ok) {
        loadPresets();
      }
    } else {
      setSaveDialog(true);
      setSaveName("");
      setSaveError("");
    }
  };

  const handleSaveNew = async () => {
    if (!saveName.trim()) { setSaveError("请输入预设名称"); return; }
    setLoading(true);
    const id = await saveJobPreset(
      saveName.trim(),
      targetCompany || "Unknown",
      targetRole || "Unknown",
      jd,
    );
    setLoading(false);
    if (id) {
      setCurrentPresetId(id);
      setSaveDialog(false);
      setSaveName("");
      setSaveError("");
      loadPresets();
    } else {
      setSaveError("保存失败");
    }
  };

  const handleDelete = async (id: string) => {
    if (currentPresetId === id) setCurrentPresetId(null);
    await deleteJobPreset(id);
    loadPresets();
  };

  const handleClearAll = async () => {
    setCurrentPresetId(null);
    await deleteAllJobPresets();
    setConfirmClear(false);
    loadPresets();
  };

  return (
    <div className="mb-5 rounded-lg border border-gray-200 bg-white px-4 py-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-gray-800">🎯 目标职位信息</span>
          {currentPresetId && (
            <span className="text-xs text-blue-500 bg-blue-50 px-2 py-0.5 rounded">
              {presets.find((p) => p.id === currentPresetId)?.name || ""}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSave}
            disabled={loading}
            className="rounded-md border border-gray-300 px-2.5 py-1 text-xs text-gray-600 hover:bg-gray-50 transition-colors disabled:opacity-50"
          >
            {loading ? "..." : currentPresetId ? "💾 更新" : "💾 保存"}
          </button>
          <div className="relative" ref={dropdownRef}>
            <button
              onClick={() => setPresetsOpen(!presetsOpen)}
              className="rounded-md border border-gray-300 px-2.5 py-1 text-xs text-gray-600 hover:bg-gray-50 transition-colors"
            >
              📂 历史
            </button>
            {presetsOpen && (
              <div className="absolute right-0 top-full mt-1 z-50 w-72 rounded-lg border border-gray-200 bg-white shadow-lg">
                <div className="p-1">
                  <button
                    onClick={handleNewPreset}
                    className="w-full flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-gray-600 hover:bg-blue-50 hover:text-blue-700 transition-colors"
                  >
                    <span className="text-blue-500 font-bold">＋</span> 新建
                  </button>

                  {presets.length > 0 && <div className="border-t border-gray-100 my-1" />}

                  {presets.length === 0 ? (
                    <p className="px-2 py-3 text-xs text-gray-400 text-center">暂无保存的预设</p>
                  ) : (
                    presets.map((p) => (
                      <div key={p.id}
                        className={`group flex items-center justify-between rounded-md px-2 py-1.5 cursor-pointer transition-colors ${
                          currentPresetId === p.id ? "bg-blue-50" : "hover:bg-gray-50"
                        }`}
                        onClick={() => handleSelectPreset(p)}
                      >
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-medium text-gray-800 truncate flex items-center gap-1">
                            {p.name}
                            {currentPresetId === p.id && <span className="text-blue-500 text-xs">✓</span>}
                          </p>
                          <p className="text-xs text-gray-400 truncate">{p.company} — {p.role}</p>
                        </div>
                        <button
                          onClick={(e) => { e.stopPropagation(); handleDelete(p.id); }}
                          className="shrink-0 ml-2 text-xs text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
                        >
                          ✕
                        </button>
                      </div>
                    ))
                  )}

                  {presets.length > 0 && <div className="border-t border-gray-100 my-1" />}

                  <button
                    onClick={() => setConfirmClear(true)}
                    className="w-full rounded-md px-2 py-1.5 text-xs text-red-400 hover:bg-red-50 hover:text-red-600 transition-colors text-left"
                  >
                    清空全部历史记录
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      <p className="mt-1 text-xs text-gray-500 leading-relaxed">
        在此填写目标公司和岗位信息，邮件生成和人选验证将基于此设置进行。
        所有搜索页面的操作都会自动使用这里的配置，一次填写，全局生效。
      </p>

      <div className="mt-2 flex items-center gap-3">
        <input
          type="text"
          value={targetCompany}
          onChange={(e) => onCompanyChange(e.target.value)}
          placeholder="目标公司（如 ByteDance）"
          className="flex-1 rounded-md border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none"
        />
        <input
          type="text"
          value={targetRole}
          onChange={(e) => onRoleChange(e.target.value)}
          placeholder="目标岗位（如 Senior Researcher）"
          className="flex-1 rounded-md border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none"
        />
        <button
          onClick={() => setJdOpen(!jdOpen)}
          className="shrink-0 rounded-md border border-gray-300 px-3 py-1.5 text-xs text-gray-500 hover:bg-gray-50 transition-colors"
        >
          {jdOpen ? "收起 JD ▲" : "展开 JD ▼"}
        </button>
      </div>

      {jdOpen && (
        <div className="mt-2">
          <textarea
            value={jd}
            onChange={(e) => onJdChange(e.target.value)}
            placeholder="职位描述（JD），如：负责 LLM 安全对齐研究..."
            rows={3}
            className="w-full rounded-md border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none resize-y"
          />
        </div>
      )}

      {saveDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30" onClick={() => setSaveDialog(false)}>
          <div className="w-80 rounded-lg bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-base font-semibold text-gray-900 mb-1">保存为新预设</h3>
            <p className="text-xs text-gray-500 mb-3">输入名称，将当前配置保存为新的职位预设</p>
            <input
              value={saveName}
              onChange={(e) => { setSaveName(e.target.value); setSaveError(""); }}
              placeholder="如：字节 AI 研究员、腾讯 CAD 算法..."
              autoFocus
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            {saveError && <p className="mt-1.5 text-xs text-red-600">{saveError}</p>}
            <div className="mt-3 flex justify-end gap-2">
              <button onClick={() => setSaveDialog(false)}
                className="rounded-md border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
              >取消</button>
              <button onClick={handleSaveNew} disabled={loading}
                className="rounded-md bg-blue-600 px-3 py-1.5 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
              >{loading ? "保存中..." : "确认保存"}</button>
            </div>
          </div>
        </div>
      )}

      {confirmClear && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30" onClick={() => setConfirmClear(false)}>
          <div className="w-80 rounded-lg bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-base font-semibold text-gray-900 mb-1">清空全部历史？</h3>
            <p className="text-xs text-gray-500 mb-4">此操作不可恢复，所有职位预设将被删除。</p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setConfirmClear(false)}
                className="rounded-md border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
              >取消</button>
              <button onClick={handleClearAll}
                className="rounded-md bg-red-600 px-3 py-1.5 text-sm text-white hover:bg-red-700"
              >确认清空</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
