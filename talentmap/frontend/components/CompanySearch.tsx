"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import type { CompanyInfo } from "@/lib/types";
import { fetchCompanyList } from "@/lib/api";

interface CompanySearchProps {
  selectedCompany: string;
  onSelect: (company: string) => void;
}

export default function CompanySearch({ selectedCompany, onSelect }: CompanySearchProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState(selectedCompany);
  const [companies, setCompanies] = useState<CompanyInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [highlightIndex, setHighlightIndex] = useState(-1);
  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const loadCompanies = useCallback(async (search?: string) => {
    setLoading(true);
    try {
      const list = await fetchCompanyList(search || undefined);
      setCompanies(list);
    } catch {
      setCompanies([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCompanies();
  }, [loadCompanies]);

  useEffect(() => {
    setQuery(selectedCompany);
  }, [selectedCompany]);

  useEffect(() => {
    if (!open) {
      setHighlightIndex(-1);
    }
  }, [open]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(e.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
        setQuery(selectedCompany);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [selectedCompany]);

  const filtered = query
    ? companies.filter((c) => c.name.toLowerCase().includes(query.toLowerCase()))
    : companies;

  useEffect(() => {
    if (open && query !== selectedCompany) {
      const timer = setTimeout(() => loadCompanies(query), 200);
      return () => clearTimeout(timer);
    }
  }, [query, open, loadCompanies, selectedCompany]);

  const handleSelect = (name: string) => {
    onSelect(name);
    setQuery(name);
    setOpen(false);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const v = e.target.value;
    setQuery(v);
    if (!open) setOpen(true);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!open) {
      if (e.key === "ArrowDown" || e.key === "Enter") {
        setOpen(true);
        e.preventDefault();
      }
      return;
    }
    if (e.key === "ArrowDown") {
      setHighlightIndex((prev) => Math.min(prev + 1, filtered.length - 1));
      e.preventDefault();
    } else if (e.key === "ArrowUp") {
      setHighlightIndex((prev) => Math.max(prev - 1, 0));
      e.preventDefault();
    } else if (e.key === "Enter") {
      if (highlightIndex >= 0 && highlightIndex < filtered.length) {
        handleSelect(filtered[highlightIndex].name);
      }
      e.preventDefault();
    } else if (e.key === "Escape") {
      setOpen(false);
      setQuery(selectedCompany);
      e.preventDefault();
    }
  };

  return (
    <div className="relative">
      <input
        ref={inputRef}
        type="text"
        value={query}
        onChange={handleInputChange}
        onFocus={() => setOpen(true)}
        onKeyDown={handleKeyDown}
        placeholder="输入公司名称搜索..."
        className="w-full rounded-md border border-gray-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
      {loading && (
        <div className="absolute right-3 top-1/2 -translate-y-1/2">
          <svg className="animate-spin h-4 w-4 text-gray-400" viewBox="0 0 24 24" fill="none">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        </div>
      )}

      {open && (
        <div
          ref={dropdownRef}
          className="absolute z-50 mt-1 w-full rounded-lg border border-gray-200 bg-white shadow-lg max-h-72 overflow-y-auto"
        >
          {filtered.length === 0 ? (
            <div className="px-3 py-4 text-sm text-gray-400 text-center">
              {loading ? "加载中..." : "未找到匹配的公司"}
            </div>
          ) : (
            filtered.map((c, i) => (
              <button
                key={c.name}
                onClick={() => handleSelect(c.name)}
                onMouseEnter={() => setHighlightIndex(i)}
                className={`w-full flex items-center justify-between px-3 py-2.5 text-sm text-left transition-colors ${
                  i === highlightIndex ? "bg-blue-50 text-blue-700" : "text-gray-700 hover:bg-gray-50"
                }`}
              >
                <span>{c.name}</span>
                <span className="text-xs text-gray-400">{c.count} 人</span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
