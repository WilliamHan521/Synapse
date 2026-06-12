"use client";

import { useState, useEffect } from "react";
import type { Draft } from "@/lib/types";
import { updateDraft } from "@/lib/api";

interface EmailPreviewProps {
  draft: Draft | null;
  onSend: (recordId: string) => void;
  onSave: () => void;
  sending: boolean;
}

export default function EmailPreview({ draft, onSend, onSave, sending }: EmailPreviewProps) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState("");

  useEffect(() => {
    if (draft) {
      setSubject(draft.subject);
      setBody(draft.body);
      setDirty(false);
      setSaveMsg("");
    }
  }, [draft?.record_id]);

  if (!draft) {
    return (
      <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center text-gray-400">
        选择候选人后点击「生成」预览邮件
      </div>
    );
  }

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateDraft(draft.record_id, subject, body);
      setDirty(false);
      setSaveMsg("已保存");
      setTimeout(() => setSaveMsg(""), 2000);
      onSave();
    } catch {
      setSaveMsg("保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between text-sm">
        <span className="font-semibold text-gray-700">
          发送给: {draft.candidate_name} &lt;{draft.candidate_email}&gt;
        </span>
        <span className="text-xs text-gray-400">草稿</span>
      </div>

      <input
        value={subject}
        onChange={(e) => { setSubject(e.target.value); setDirty(true); }}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium focus:border-blue-500 focus:outline-none"
        placeholder="邮件主题"
      />

      <textarea
        value={body}
        onChange={(e) => { setBody(e.target.value); setDirty(true); }}
        rows={12}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none resize-y"
        placeholder="邮件正文"
      />

      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          <button
            onClick={handleSave}
            disabled={saving || !dirty}
            className="rounded-lg bg-gray-600 px-4 py-2 text-sm text-white hover:bg-gray-700 disabled:opacity-50"
          >
            {saving ? "保存中..." : "保存草稿"}
          </button>
          {saveMsg && <span className="self-center text-xs text-green-600">{saveMsg}</span>}
        </div>
        <button
          onClick={() => onSend(draft.record_id)}
          disabled={sending}
          className="rounded-lg bg-green-600 px-4 py-2 text-sm text-white hover:bg-green-700 disabled:opacity-50"
        >
          {sending ? "发送中..." : "发送邮件"}
        </button>
      </div>
    </div>
  );
}
