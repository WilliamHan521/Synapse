'use client';

import type { VerifyResult } from "@/lib/types";

interface RepoInfo {
  description: string;
  stars: number;
  html_url: string;
  language?: string;
  topics?: string[];
  repo_full_name?: string;
  commit_count?: number;
  recent_commits?: string[];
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
    llm_score: number | null;
    skill_tags?: { cn?: string[]; en?: string[] };
    followers?: number;
    public_repos?: number;
    hireable?: boolean | null;
    account_created_at?: string | null;
    twitter_username?: string;
    own_repos?: RepoInfo[];
    contrib_repos?: RepoInfo[];
  };
  selected: boolean;
  onToggle: (id: string) => void;
  hasDraft: boolean;
  onGenerate: (id: string) => void;
  onSend: (id: string) => void;
  onVerify?: (id: string) => void;
  verifyOverride?: VerifyResult | null;
  verifyingId?: string | null;
  generating: boolean;
  sending: boolean;
}

function formatStars(n: number): string {
  if (n >= 1000) return (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k';
  return String(n);
}

function formatAccountAge(createdAt: string): string {
  const created = new Date(createdAt);
  const now = new Date();
  const years = now.getFullYear() - created.getFullYear();
  return `${years}年`;
}

function RepoBlock({ repo }: { repo: RepoInfo }) {
  const displayName = repo.repo_full_name || repo.html_url?.replace("https://github.com/", "") || "";
  const commitMsg = repo.recent_commits?.[0] || "";
  return (
    <a
      href={repo.html_url}
      target="_blank"
      rel="noopener noreferrer"
      className="block rounded border border-gray-100 bg-gray-50 px-2.5 py-1.5 text-xs hover:bg-gray-100 transition"
    >
      <span className="font-medium text-gray-700">{displayName}</span>
      <span className="text-yellow-600 ml-1">★{formatStars(repo.stars)}</span>
      {repo.language && (
        <span className="ml-1 inline-block rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
          {repo.language}
        </span>
      )}
      {repo.topics && repo.topics.length > 0 && (
        <span className="ml-1 text-gray-400">
          topics: {repo.topics.slice(0, 3).join(", ")}
        </span>
      )}
      {repo.description && (
        <p className="text-gray-500 truncate mt-0.5">{repo.description.slice(0, 120)}</p>
      )}
      {commitMsg && (
        <p className="text-gray-400 truncate mt-0.5">
          📝 {commitMsg.slice(0, 100)}
        </p>
      )}
    </a>
  );
}

export default function GithubCandidateCard({
  candidate, selected, onToggle, hasDraft, onGenerate, onSend, onVerify,
  verifyOverride, verifyingId,
  generating, sending,
}: GithubCandidateCardProps) {
  const llmVerified = verifyOverride?.verified ?? candidate.llm_verified;
  const matchReason = verifyOverride?.match_reason ?? candidate.llm_match_reason;
  const evaluation = verifyOverride?.evaluation ?? candidate.llm_evaluation;
  const llmScore = verifyOverride?.score ?? candidate.llm_score;
  const isVerifying = verifyingId === candidate.id;
  const skillTags = verifyOverride?.cn_tags
    ? { en: verifyOverride.en_tags || [], cn: verifyOverride.cn_tags || [] }
    : (candidate.skill_tags || {});

  const ownRepos = candidate.own_repos || [];
  const contribRepos = candidate.contrib_repos || [];
  const hasNewRepoData = ownRepos.length > 0 || contribRepos.length > 0;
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
          <div className="flex items-center gap-2 flex-wrap">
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
            {candidate.hireable === true && (
              <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded">
                💼 可沟通
              </span>
            )}
          </div>

          {candidate.email && (
            <p className="text-sm text-gray-600">📧 邮箱：{candidate.email}</p>
          )}
          {candidate.github_url && (
            <p className="text-sm text-gray-500">
              🐙 GitHub：{' '}
              <a href={candidate.github_url} target="_blank" rel="noopener noreferrer" className="underline">
                {candidate.github_username}
              </a>
              {candidate.followers ? (
                <span className="ml-2">👥 {candidate.followers} followers</span>
              ) : null}
              {candidate.public_repos ? (
                <span className="ml-2">📦 {candidate.public_repos} 公开仓库</span>
              ) : null}
              {candidate.account_created_at ? (
                <span className="ml-2">· 加入于 {formatAccountAge(candidate.account_created_at)}</span>
              ) : null}
            </p>
          )}
          {candidate.twitter_username && (
            <p className="text-sm text-gray-500">
              🐦 Twitter：{' '}
              <a href={`https://twitter.com/${candidate.twitter_username}`} target="_blank" rel="noopener noreferrer" className="underline">
                @{candidate.twitter_username}
              </a>
            </p>
          )}
          {candidate.blog && (
            <p className="text-sm text-gray-500">🌐 博客：{candidate.blog}</p>
          )}
          {candidate.location && (
            <p className="text-sm text-gray-500">📍 地址：{candidate.location}</p>
          )}
          {candidate.bio && (
            <p className="text-sm text-gray-500 mt-1 line-clamp-2">{candidate.bio}</p>
          )}

          {isVerifying && (
            <div className="rounded bg-blue-50 border border-blue-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-blue-700 font-medium">⏳ AI 验证中...</span>
            </div>
          )}
          {!isVerifying && llmVerified === true && (
            <div className="rounded bg-green-50 border border-green-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-green-700 font-medium">✅ AI 验证通过 · 匹配度 {llmScore ?? "?"}/100</span>
              {matchReason && (
                <p className="text-green-600 mt-0.5">{matchReason}</p>
              )}
              {evaluation && (
                <p className="text-gray-600 mt-1">{evaluation}</p>
              )}
            </div>
          )}
          {!isVerifying && llmVerified === false && (
            <div className="rounded bg-yellow-50 border border-yellow-200 px-2.5 py-1.5 text-xs mt-2">
              <span className="text-yellow-700 font-medium">⚠️ AI 验证未通过 · 匹配度 {llmScore ?? "?"}/100</span>
              {matchReason && (
                <p className="text-yellow-600 mt-0.5">{matchReason}</p>
              )}
              {evaluation && (
                <p className="text-gray-600 mt-1">{evaluation}</p>
              )}
            </div>
          )}

          {!isVerifying && (
            <div className="mt-2 space-y-1">
              {Array.isArray(skillTags.en) && skillTags.en.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {skillTags.en.map((tag) => (
                    <span key={tag} className="rounded bg-blue-50 text-blue-700 text-xs px-2 py-0.5 border border-blue-100">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
              {Array.isArray(skillTags.cn) && skillTags.cn.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {skillTags.cn.map((tag) => (
                    <span key={tag} className="rounded bg-purple-50 text-purple-700 text-xs px-2 py-0.5 border border-purple-100">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 个人项目 */}
          {ownRepos.length > 0 && (
            <div className="mt-2">
              <p className="text-xs text-gray-400 mb-1">📦 个人项目（{ownRepos.length}）</p>
              <div className="space-y-1">
                {ownRepos.slice(0, maxVisible).map((repo, i) => (
                  <RepoBlock key={repo.repo_full_name || i} repo={repo} />
                ))}
              </div>
              {ownRepos.length > maxVisible && (
                <p className="text-xs text-gray-400 mt-1">+{ownRepos.length - maxVisible} 更多</p>
              )}
            </div>
          )}

          {/* 贡献项目 */}
          {contribRepos.length > 0 && (
            <div className="mt-2">
              <p className="text-xs text-gray-400 mb-1">🔗 贡献项目（{contribRepos.length}）</p>
              <div className="space-y-1">
                {contribRepos.slice(0, maxVisible).map((repo, i) => (
                  <RepoBlock key={repo.repo_full_name || i} repo={repo} />
                ))}
              </div>
              {contribRepos.length > maxVisible && (
                <p className="text-xs text-gray-400 mt-1">+{contribRepos.length - maxVisible} 更多</p>
              )}
            </div>
          )}

          {/* 后备：旧 repos JSON（当新表数据不可用时） */}
          {!hasNewRepoData && repoEntries.length > 0 && (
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
                    {info.language && (
                      <span className="ml-1 inline-block rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
                        {info.language}
                      </span>
                    )}
                    {info.description && (
                      <p className="text-gray-500 truncate mt-0.5">{info.description}</p>
                    )}
                  </a>
                ))}
              </div>
              {extra > 0 && (
                <p className="text-xs text-gray-400 mt-1">+{extra} 更多</p>
              )}
            </div>
          )}

          <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
            <span>📊 贡献：{candidate.commit_count} commits</span>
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
          {onVerify && (
            <button
              onClick={(e) => { e.stopPropagation(); onVerify(candidate.id); }}
              disabled={isVerifying}
              className="rounded bg-purple-500 px-3 py-1 text-xs text-white hover:bg-purple-600 disabled:opacity-50"
            >
              {isVerifying ? "..." : "🧪 验证"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
