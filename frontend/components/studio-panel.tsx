"use client";

import { useState } from "react";

// ── Types ────────────────────────────────────────────────────────────────────

type TabId = "methodology" | "findings" | "gaps" | "suggestions";

type MethodologyItem = { method: string; paper_id: string; citation?: number };
type FindingItem     = { finding: string; paper_id: string; citation?: number };
type GapItem         = { type: string; description: string; paper_id: string };

type AnyItem = MethodologyItem | FindingItem | GapItem;

type DiscoveryData = {
  methodologies?:    AnyItem[] | Record<string, AnyItem[]>;
  findings?:         AnyItem[] | Record<string, AnyItem[]>;
  gaps?:             AnyItem[] | Record<string, AnyItem[]>;
  suggested_queries?: string[];
};

type StudioPanelProps = {
  discovery?:        DiscoveryData | null;
  queryType?:        string;
  onSuggestedQuery?: (query: string) => void;
};

// ── Helpers ──────────────────────────────────────────────────────────────────

function toList(data: AnyItem[] | Record<string, AnyItem[]> | undefined): AnyItem[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  const result: AnyItem[] = [];
  Object.values(data).forEach((arr) => arr.forEach((item) => result.push(item)));
  return result;
}

function getStr(item: AnyItem, key: string): string {
  return (item as Record<string, string>)[key] ?? "";
}

// ── Component ────────────────────────────────────────────────────────────────

export default function StudioPanel({
  discovery        = null,
  queryType        = "simple",
  onSuggestedQuery,
}: StudioPanelProps) {

  const defaultTab: TabId =
    queryType === "gap_analysis" ? "gaps"     :
    queryType === "findings"     ? "findings" :
    "methodology";

  const [activeTab, setActiveTab] = useState<TabId>(defaultTab);

  const methodologies = toList(discovery?.methodologies);
  const findings      = toList(discovery?.findings);
  const gaps          = toList(discovery?.gaps);
  const suggestions   = discovery?.suggested_queries ?? [];

  type TabConfig = {
    id:     TabId;
    label:  string;
    count:  number;
    border: string;
    badge:  string;
    card:   string;
    num:    string;
  };

  const tabs: TabConfig[] = [
    {
      id:     "methodology",
      label:  "Methods",
      count:  methodologies.length,
      border: "border-blue-500",
      badge:  "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300",
      card:   "border-blue-200 dark:border-blue-800/50 bg-blue-50/50 dark:bg-blue-950/20",
      num:    "text-blue-700 dark:text-blue-300 bg-blue-100 dark:bg-blue-900/50",
    },
    {
      id:     "findings",
      label:  "Findings",
      count:  findings.length,
      border: "border-emerald-500",
      badge:  "bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300",
      card:   "border-emerald-200 dark:border-emerald-800/50 bg-emerald-50/50 dark:bg-emerald-950/20",
      num:    "text-emerald-700 dark:text-emerald-300 bg-emerald-100 dark:bg-emerald-900/50",
    },
    {
      id:     "gaps",
      label:  "Gaps",
      count:  gaps.length,
      border: "border-amber-500",
      badge:  "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300",
      card:   "border-amber-200 dark:border-amber-800/50 bg-amber-50/50 dark:bg-amber-950/20",
      num:    "text-amber-700 dark:text-amber-300 bg-amber-100 dark:bg-amber-900/50",
    },
    {
      id:     "suggestions",
      label:  "Follow-ups",
      count:  suggestions.length,
      border: "border-purple-500",
      badge:  "bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300",
      card:   "border-purple-200 dark:border-purple-800/50 bg-purple-50/50 dark:bg-purple-950/20",
      num:    "text-purple-700 dark:text-purple-300 bg-purple-100 dark:bg-purple-900/50",
    },
  ];

  const active = tabs.find((t) => t.id === activeTab) ?? tabs[0];

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col h-full border-l border-border overflow-hidden">

      {/* Header */}
      <div className="shrink-0 px-4 py-3 border-b border-border bg-background">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-xs font-semibold text-foreground">
              Analysis Studio
            </h3>
            <p className="text-[10px] text-muted-foreground mt-0.5">
              Methods · Findings · Gaps
            </p>
          </div>
          {discovery && (
            <span className="text-[9px] font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-100 dark:bg-emerald-900/30 rounded-full px-2 py-0.5">
              Live
            </span>
          )}
        </div>
      </div>

      {/* Tab bar */}
      <div className="flex border-b border-border shrink-0">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={
              "flex-1 flex items-center justify-center gap-1 px-1 py-2.5 text-[10px] font-medium border-b-2 transition-all " +
              (activeTab === tab.id
                ? tab.border + " text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground")
            }
          >
            {tab.label}
            {tab.count > 0 && (
              <span
                className={
                  "rounded-full px-1.5 py-0.5 text-[9px] font-bold " +
                  (activeTab === tab.id
                    ? tab.badge
                    : "bg-muted text-muted-foreground")
                }
              >
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">

        {/* No data yet */}
        {!discovery && (
          <div className="flex flex-col items-center justify-center h-40 text-center gap-2">
            <span className="text-2xl opacity-20">🔬</span>
            <p className="text-xs text-muted-foreground max-w-[180px] leading-relaxed">
              Ask a research question to populate the Analysis Studio
            </p>
          </div>
        )}

        {/* Methodology tab */}
        {activeTab === "methodology" && discovery && (
          methodologies.length === 0
            ? <Empty msg="No methodologies extracted. Try: 'What methodology does X use?'" />
            : methodologies.map((item, i) => (
                <Card key={i} num={"M" + String(i + 1)} text={getStr(item, "method")} paperId={getStr(item, "paper_id")} tab={active} />
              ))
        )}

        {/* Findings tab */}
        {activeTab === "findings" && discovery && (
          findings.length === 0
            ? <Empty msg="No findings yet. Try: 'What results did X achieve?'" />
            : findings.map((item, i) => (
                <Card key={i} num={"F" + String(i + 1)} text={getStr(item, "finding")} paperId={getStr(item, "paper_id")} tab={active} />
              ))
        )}

        {/* Gaps tab */}
        {activeTab === "gaps" && discovery && (
          gaps.length === 0
            ? <Empty msg="No gaps found. Try: 'What are the limitations of X?'" />
            : gaps.map((item, i) => (
                <Card key={i} num={"G" + String(i + 1)} text={getStr(item, "description")} paperId={getStr(item, "paper_id")} tab={active} />
              ))
        )}

        {/* Suggestions tab */}
        {activeTab === "suggestions" && discovery && (
          suggestions.length === 0
            ? <Empty msg="Follow-up suggestions appear after the first response." />
            : suggestions.map((q, i) => (
                <button
                  key={i}
                  onClick={() => onSuggestedQuery?.(q)}
                  className="w-full text-left rounded-lg border border-border bg-card hover:bg-accent p-3 text-sm text-foreground transition-all"
                >
                  <span className="text-purple-500 mr-2">→</span>
                  {q}
                </button>
              ))
        )}

      </div>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

type CardProps = {
  num:     string;
  text:    string;
  paperId: string;
  tab:     { card: string; num: string; badge: string };
};

function Card({ num, text, paperId, tab }: CardProps) {
  return (
    <div className={"rounded-lg border p-3 " + tab.card}>
      <div className="flex items-start gap-2">
        <span className={"shrink-0 mt-0.5 text-[10px] font-bold rounded px-1.5 py-0.5 " + tab.num}>
          {num}
        </span>
        <p className="text-sm text-foreground leading-relaxed flex-1">{text}</p>
      </div>
      {paperId && paperId !== "unknown" && (
        <div className="mt-1.5 pl-7">
          <span className={"text-[9px] font-semibold rounded px-1.5 py-0.5 " + tab.badge}>
            {paperId}
          </span>
        </div>
      )}
    </div>
  );
}

function Empty({ msg }: { msg: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center gap-2">
      <span className="text-2xl opacity-20">—</span>
      <p className="text-xs text-muted-foreground max-w-[180px] leading-relaxed">{msg}</p>
    </div>
  );
}