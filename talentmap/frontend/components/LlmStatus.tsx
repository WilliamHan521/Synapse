"use client";

import { useState, useEffect } from "react";
import { fetchLLMHealth } from "@/lib/api";
import type { LlmHealth } from "@/lib/types";

export default function LlmStatus() {
  const [health, setHealth] = useState<LlmHealth | null>(null);

  useEffect(() => {
    const check = async () => {
      try {
        const h = await fetchLLMHealth();
        setHealth(h);
      } catch {
        setHealth({ status: "disconnected" });
      }
    };
    check();
    const id = setInterval(check, 30000);
    return () => clearInterval(id);
  }, []);

  if (!health) return null;

  const connected = health.status === "connected";

  return (
    <div className="flex items-center gap-1.5 text-xs" title={connected ? `LLM: ${health.model}` : `LLM 离线: ${health.error || ""}`}>
      <span className={`inline-block w-2 h-2 rounded-full ${connected ? "bg-green-500" : "bg-red-400"}`} />
      <span className={connected ? "text-green-700" : "text-red-500"}>
        {connected ? (health.model || "LLM") : "LLM 离线"}
      </span>
    </div>
  );
}
