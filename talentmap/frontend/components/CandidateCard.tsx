"use client";

import type { Candidate } from "@/lib/types";

interface CandidateCardProps {
  candidate: Candidate;
  selected: boolean;
  onToggle: (id: string) => void;
  hasDraft: boolean;
  onGenerate: (id: string) => void;
  onSend: (id: string) => void;
  generating: boolean;
  sending: boolean;
  onVerify?: (id: string) => void;
  verifying?: boolean;
}

export default function CandidateCard({
  candidate, selected, onToggle, hasDraft, onGenerate, onSend,
  generating, sending, onVerify, verifying,
}: CandidateCardProps) {
  return (
    <div className={`rounded-lg border p-4 ${selected ? "border-blue-500 bg-blue-50" : "border-gray-200"}`}>
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={selected}
          onChange={(e) => { e.stopPropagation(); onToggle(candidate.id); }}
          className="mt-1 h-5 w-5 rounded"
        />
        <div className="flex-1 min-w-0">
          <h3 className="text-lg font-semibold text-gray-900">{candidate.name}</h3>
          <p className="text-sm text-gray-600 truncate">
            {candidate.affiliation}
            {candidate.inferred_company && (
              <span className="ml-2 rounded bg-purple-100 px-1.5 py-0.5 text-xs text-purple-700">🔍 {candidate.inferred_company}</span>
            )}
          </p>
          <p className={`text-sm mt-0.5 ${candidate.email ? "text-green-700" : "text-gray-400"}`}>
            {candidate.email || "暂无邮箱"}
            {candidate.email && candidate.email_verified && (
              <span className="ml-1 text-green-600 font-medium" title="邮箱已验证">✅</span>
            )}
          </p>
          <div className="mt-2 flex flex-wrap gap-1">
            {candidate.topics.slice(0, 5).map((t) => (
              <span key={t} className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-700">{t}</span>
            ))}
          </div>
          <div className="mt-2 flex gap-4 text-sm text-gray-500">
            <span>📄 论文: {candidate.paper_count}</span>
            <span>📊 引用: {candidate.citation_count}</span>
            {candidate.h_index != null && <span>🏆 h指数: {candidate.h_index}</span>}
            <span className={candidate.has_email ? "text-green-600" : "text-orange-500"}>
              {candidate.has_email ? "✅ 有邮箱" : "❌ 邮箱缺失"}
            </span>
          </div>
          {/* LLM 验证结果 */}
          {!verifying && candidate.llm_verified === true && (
            <div className="rounded bg-green-50 border border-green-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-green-700 font-medium">✅ AI 验证通过 · 匹配度 {candidate.llm_score ?? "?"}/100</span>
              {candidate.llm_match_reason && (
                <p className="text-green-600 mt-0.5">{candidate.llm_match_reason}</p>
              )}
              {candidate.llm_evaluation && (
                <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>
              )}
            </div>
          )}
          {!verifying && candidate.llm_verified === false && (
            <div className="rounded bg-yellow-50 border border-yellow-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-yellow-700 font-medium">⚠️ AI 验证未通过 · 匹配度 {candidate.llm_score ?? "?"}/100</span>
              {candidate.llm_match_reason && (
                <p className="text-yellow-600 mt-0.5">{candidate.llm_match_reason}</p>
              )}
              {candidate.llm_evaluation && (
                <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>
              )}
            </div>
          )}
          {/* 技能标签 */}
          {(candidate.skill_tags?.en?.length ?? 0) > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {candidate.skill_tags?.en?.map((tag) => (
                <span key={tag} className="rounded bg-blue-50 text-blue-700 text-xs px-2 py-0.5 border border-blue-100">
                  {tag}
                </span>
              ))}
            </div>
          )}
          {(candidate.skill_tags?.cn?.length ?? 0) > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {candidate.skill_tags?.cn?.map((tag) => (
                <span key={tag} className="rounded bg-purple-50 text-purple-700 text-xs px-2 py-0.5 border border-purple-100">
                  {tag}
                </span>
              ))}
            </div>
          )}
          {candidate.recent_papers && candidate.recent_papers.length > 0 && (
            <div className="mt-2 border-t pt-2 space-y-1">
              <p className="text-xs text-gray-400">📄 代表作（共{candidate.paper_count}篇，展示前3篇）</p>
              {candidate.recent_papers.slice(0, 3).map((p, i) => (
                <div key={i} className="text-sm">
                  <a
                    href={p.url || "#"}
                    target={p.url ? "_blank" : undefined}
                    rel={p.url ? "noopener noreferrer" : undefined}
                    className="text-blue-600 hover:text-blue-800 hover:underline truncate block"
                    title={p.title}
                  >
                    {p.title}
                  </a>
                  <span className="text-gray-500 text-xs">
                    {p.venue} ({p.year}) · 引用: {p.citation_count ?? "?"}
                  </span>
                  {p.abstract && (
                    <p className="text-gray-400 text-xs truncate mt-0.5">{p.abstract.slice(0, 100)}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="flex flex-col gap-1.5 shrink-0">
          {hasDraft && (
            <span className="rounded bg-blue-100 px-2 py-0.5 text-xs text-blue-700 text-center">草稿</span>
          )}
          <button
            onClick={(e) => { e.stopPropagation(); onGenerate(candidate.id); }}
            disabled={generating}
            className="rounded bg-blue-500 px-3 py-1 text-xs text-white hover:bg-blue-600 disabled:opacity-50"
          >
            {generating ? "..." : hasDraft ? "更新" : "生成"}
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); onSend(candidate.id); }}
            disabled={sending || !candidate.has_email}
            className="rounded bg-green-600 px-3 py-1 text-xs text-white hover:bg-green-700 disabled:opacity-50"
          >
            {sending ? "..." : "发送"}
          </button>
          {onVerify && (
            <button
              onClick={(e) => { e.stopPropagation(); onVerify(candidate.id); }}
              disabled={verifying || sending}
              className="rounded bg-purple-500 px-3 py-1 text-xs text-white hover:bg-purple-600 disabled:opacity-50"
            >
              {verifying ? "..." : "🧪 验证"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
