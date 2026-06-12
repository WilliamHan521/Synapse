"use client";

type ViewType = "keyword-converter" | "talent-search";

interface SideNavProps {
  activeView: ViewType;
  onViewChange: (view: ViewType) => void;
}

const navItems: { id: ViewType; label: string; icon: string }[] = [
  { id: "keyword-converter", label: "关键词生成", icon: "📝" },
  { id: "talent-search", label: "人才搜索", icon: "🔍" },
];

export default function SideNav({ activeView, onViewChange }: SideNavProps) {
  return (
    <nav className="w-16 shrink-0">
      <div className="sticky top-4 flex flex-col gap-1 rounded-lg border border-gray-200 bg-white p-2">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => onViewChange(item.id)}
            title={item.label}
            className={`flex flex-col items-center gap-0.5 rounded-md px-2 py-2 text-xs transition-colors ${
              activeView === item.id
                ? "bg-blue-100 text-blue-700 font-semibold"
                : "text-gray-500 hover:bg-gray-100 hover:text-gray-700"
            }`}
          >
            <span className="text-lg">{item.icon}</span>
            <span className="leading-tight text-center">{item.label}</span>
          </button>
        ))}
      </div>
    </nav>
  );
}
