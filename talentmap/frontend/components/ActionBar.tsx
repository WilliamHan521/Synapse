"use client";

interface ActionBarProps {
  selectedCount: number;
  totalCount: number;
  targetCompany: string;
  targetRole: string;
  jd: string;
  onTargetCompanyChange: (v: string) => void;
  onTargetRoleChange: (v: string) => void;
  onJdChange: (v: string) => void;
  onClearSelection: () => void;
  onGenerate: (company: string, role: string) => void;
  onSend: (company: string, role: string) => void;
  onVerify?: () => void;
  generating: boolean;
  sending: boolean;
  verifying?: boolean;
  hideJobInputs?: boolean;
}

export default function ActionBar({
  selectedCount, totalCount,
  targetCompany, targetRole, jd,
  onTargetCompanyChange, onTargetRoleChange, onJdChange,
  onClearSelection, onGenerate, onSend, onVerify,
  generating, sending, verifying, hideJobInputs,
}: ActionBarProps) {
  return (
    <div className="space-y-3">
      {!hideJobInputs && (
        <>
          <div className="flex items-center gap-3">
            <input
              type="text"
              value={targetCompany}
              onChange={(e) => onTargetCompanyChange(e.target.value)}
              placeholder="目标公司 (如 ByteDance，可选)"
              className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
            <input
              type="text"
              value={targetRole}
              onChange={(e) => onTargetRoleChange(e.target.value)}
              placeholder="目标岗位 (如 Senior Researcher，可选)"
              className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div className="space-y-2">
            <textarea
              value={jd}
              onChange={(e) => onJdChange(e.target.value)}
              placeholder="职位描述 (JD)，如：负责 LLM 安全对齐研究...（可选）"
              rows={2}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none resize-y"
            />
          </div>
        </>
      )}

      <div className="flex items-center justify-between rounded-lg bg-white p-4 shadow">
        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-600">
            已选 {selectedCount} / {totalCount}
          </span>
          <button onClick={onClearSelection} className="text-sm text-gray-500 hover:underline">清除</button>
        </div>
        <div className="flex gap-2">
          {onVerify && (
            <button
              onClick={onVerify}
              disabled={selectedCount === 0 || verifying}
              className="rounded-lg bg-purple-600 px-4 py-2 text-sm text-white hover:bg-purple-700 disabled:opacity-50"
            >
              {verifying ? "验证中..." : `全部验证 (${selectedCount})`}
            </button>
          )}
          <button
            onClick={() => onGenerate(targetCompany || "Unknown", targetRole || "Researcher")}
            disabled={selectedCount === 0 || generating}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {generating ? "生成中..." : `全部生成 (${selectedCount})`}
          </button>
          <button
            onClick={() => onSend(targetCompany || "Unknown", targetRole || "Researcher")}
            disabled={selectedCount === 0 || sending}
            className="rounded-lg bg-green-600 px-4 py-2 text-sm text-white hover:bg-green-700 disabled:opacity-50"
          >
            {sending ? "发送中..." : `全部发送 (${selectedCount})`}
          </button>
        </div>
      </div>
    </div>
  );
}
