'use client';

interface RepoInfo {
  description: string;
  stars: number;
  html_url: string;
}

interface GithubCandidateCardProps {
  candidate: {
    id: string;
    email: string;
    name: string;
    github_username: string;
    github_url: string;
    avatar_url: string;
    company: string;
    blog: string;
    location: string;
    bio: string;
    repo_names: string[];
    repos: Record<string, RepoInfo>;
    commit_count: number;
    llm_verified: boolean | null;
    llm_evaluation: string;
    llm_match_reason: string;
    inferred_company: string;
  };
  selected: boolean;
  onToggle: (id: string) => void;
  hasDraft: boolean;
  onGenerate: (id: string) => void;
  onSend: (id: string) => void;
  generating: boolean;
  sending: boolean;
}

function formatStars(n: number): string {
  if (n >= 1000) return (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k';
  return String(n);
}

export default function GithubCandidateCard({
  candidate, selected, onToggle, hasDraft, onGenerate, onSend,
  generating, sending,
}: GithubCandidateCardProps) {
  const repoEntries = Object.entries(candidate.repos || {});
  const maxVisible = 3;
  const visible = repoEntries.slice(0, maxVisible);
  const extra = repoEntries.length - maxVisible;

  return (
    <div className={`rounded-lg border p-4 ${selected ? "border-blue-500 bg-blue-50" : "border-gray-200"} mb-4`}>
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={selected}
          onChange={(e) => { e.stopPropagation(); onToggle(candidate.id); }}
          className="mt-1 h-5 w-5 rounded"
        />
        {candidate.avatar_url && (
          <img src={candidate.avatar_url} alt="" className="w-12 h-12 rounded-full" />
        )}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-lg truncate">
              {candidate.name || candidate.github_username}
            </h3>
            {candidate.company && (
              <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded">
                {candidate.company}
              </span>
            )}
            {candidate.inferred_company && !candidate.company && (
              <span className="text-xs bg-purple-100 text-purple-700 px-2 py-0.5 rounded">
                🔍 {candidate.inferred_company}
              </span>
            )}
          </div>

          {candidate.email && (
            <p className="text-sm text-gray-600">✉️ {candidate.email}</p>
          )}
          {candidate.github_url && (
            <p className="text-sm text-gray-500">
              🐙{' '}
              <a href={candidate.github_url} target="_blank" rel="noopener noreferrer" className="underline">
                {candidate.github_username}
              </a>
            </p>
          )}
          {candidate.blog && (
            <p className="text-sm text-gray-500">🌐 {candidate.blog}</p>
          )}
          {candidate.location && (
            <p className="text-sm text-gray-500">📍 {candidate.location}</p>
          )}
          {candidate.bio && (
            <p className="text-sm text-gray-500 mt-1 line-clamp-2">{candidate.bio}</p>
          )}

          {candidate.llm_verified === true && (
            <div className="rounded bg-green-50 border border-green-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-green-700 font-medium">✅ AI 验证通过</span>
              {candidate.llm_match_reason && (
                <p className="text-green-600 mt-0.5">{candidate.llm_match_reason}</p>
              )}
              {candidate.llm_evaluation && (
                <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>
              )}
            </div>
          )}
          {candidate.llm_verified === false && (
            <div className="rounded bg-yellow-50 border border-yellow-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-yellow-700 font-medium">⚠️ AI 验证未通过</span>
              {candidate.llm_match_reason && (
                <p className="text-yellow-600 mt-0.5">{candidate.llm_match_reason}</p>
              )}
              {candidate.llm_evaluation && (
                <p className="text-gray-600 mt-1">{candidate.llm_evaluation}</p>
              )}
            </div>
          )}

          {repoEntries.length > 0 && (
            <div className="mt-2">
              <p className="text-xs text-gray-400 mb-1">📦 贡献仓库（{repoEntries.length}）</p>
              <div className="space-y-1">
                {visible.map(([name, info]) => (
                  <a
                    key={name}
                    href={info.html_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block rounded border border-gray-100 bg-gray-50 px-2.5 py-1.5 text-xs hover:bg-gray-100 transition"
                  >
                    <span className="font-medium text-gray-700">{name}</span>
                    <span className="text-yellow-600 ml-1">★{formatStars(info.stars)}</span>
                    <p className="text-gray-500 truncate mt-0.5">{info.description}</p>
                  </a>
                ))}
              </div>
              {extra > 0 && (
                <p className="text-xs text-gray-400 mt-1">+{extra} 更多</p>
              )}
            </div>
          )}

          <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
            <span>📊 {candidate.commit_count} commits</span>
          </div>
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
            disabled={sending || !candidate.email}
            className="rounded bg-green-600 px-3 py-1 text-xs text-white hover:bg-green-700 disabled:opacity-50"
          >
            {sending ? "..." : "发送"}
          </button>
        </div>
      </div>
    </div>
  );
}
