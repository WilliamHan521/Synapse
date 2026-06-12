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
}

export default function CandidateCard({
  candidate, selected, onToggle, hasDraft, onGenerate, onSend,
  generating, sending,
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
            <span>papers: {candidate.paper_count}</span>
            <span>citations: {candidate.citation_count}</span>
            {candidate.h_index && <span>h-index: {candidate.h_index}</span>}
            <span className={candidate.has_email ? "text-green-600" : "text-orange-500"}>
              {candidate.has_email ? "有邮箱" : "邮箱缺失"}
            </span>
          </div>
          {candidate.recent_papers && candidate.recent_papers.length > 0 && (
            <div className="mt-2 border-t pt-2 space-y-1">
              {candidate.recent_papers.slice(0, 3).map((p, i) => (
                <a
                  key={i}
                  href={p.url || "#"}
                  target={p.url ? "_blank" : undefined}
                  rel={p.url ? "noopener noreferrer" : undefined}
                  className={`block text-sm ${p.url ? "text-blue-600 hover:text-blue-800 hover:underline" : "text-gray-700"} truncate`}
                  title={p.title}
                >
                  {p.title} ({p.year})
                </a>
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
        </div>
      </div>
    </div>
  );
}
