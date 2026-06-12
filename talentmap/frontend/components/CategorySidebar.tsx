"use client";

import { useState } from "react";
import type { CategoryGroup } from "@/lib/types";

interface CategorySidebarProps {
  categories: CategoryGroup[];
  selectedCategory: string | null;
  selectedSubCategory: string | null;
  onSelectCategory: (cat: string | null, sub: string | null) => void;
  mode: 'papers' | 'github';
}

export default function CategorySidebar({
  categories, selectedCategory, selectedSubCategory, onSelectCategory, mode,
}: CategorySidebarProps) {
  const [expanded, setExpanded] = useState<Set<string>>(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem("tm_expanded_categories");
      if (saved) return new Set(JSON.parse(saved));
    }
    return new Set();
  });

  const toggleExpand = (cat: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(cat)) next.delete(cat);
      else next.add(cat);
      localStorage.setItem("tm_expanded_categories", JSON.stringify(Array.from(next)));
      return next;
    });
  };

  return (
    <div className="space-y-1">
      <button
        onClick={() => onSelectCategory(null, null)}
        className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
          !selectedCategory && !selectedSubCategory
            ? "bg-blue-100 text-blue-800 font-medium"
            : "text-gray-700 hover:bg-gray-100"
        }`}
      >
        全部
      </button>
      {categories.map((group) => (
        <div key={group.category}>
          <button
            onClick={() => {
              toggleExpand(group.category);
              onSelectCategory(group.category, null);
            }}
            className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors flex items-center justify-between ${
              selectedCategory === group.category && !selectedSubCategory
                ? "bg-blue-100 text-blue-800 font-medium"
                : "text-gray-700 hover:bg-gray-100"
            }`}
          >
            <span className="truncate">{group.category}</span>
            <span className="text-[10px] text-gray-400 ml-1">
              {mode === 'github'
                ? group.items.reduce((s, i) => s + i.github_count, 0)
                : group.items.reduce((s, i) => s + i.paper_count, 0)}
            </span>
            <svg
              className={`w-3.5 h-3.5 shrink-0 transition-transform ${expanded.has(group.category) ? "rotate-90" : ""}`}
              fill="none" stroke="currentColor" viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
            </svg>
          </button>
          {expanded.has(group.category) && (
            <div className="ml-3 space-y-0.5">
              {group.items.map((item) => (
                <button
                  key={item.sub_category}
                  onClick={() => onSelectCategory(group.category, item.sub_category)}
                  className={`w-full text-left px-3 py-1.5 rounded-lg text-xs transition-colors flex items-center justify-between ${
                    selectedSubCategory === item.sub_category
                      ? "bg-blue-50 text-blue-700 font-medium"
                      : "text-gray-600 hover:bg-gray-50"
                  }`}
                >
                  <span className="truncate">{item.sub_category}</span>
                  <span className="text-[10px] text-gray-400 ml-1">{mode === 'github' ? item.github_count : item.paper_count}</span>
                  <span className={`shrink-0 ml-1 text-[10px] ${
                    item.scarcity_score >= 9 ? "text-red-500" :
                    item.scarcity_score >= 7 ? "text-orange-500" :
                    item.scarcity_score >= 4 ? "text-yellow-600" :
                    "text-green-600"
                  }`}>
                    {item.scarcity_score}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
