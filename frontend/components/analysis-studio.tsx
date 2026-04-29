"use client";

import { useStore } from "@/lib/store";
import type { MethodologyRow, FindingRow, GapItem } from "@/lib/types";

function normalizeMethodology(
  data: MethodologyRow[] | Record<string, MethodologyRow[]> | undefined
): MethodologyRow[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  const out: MethodologyRow[] = [];
  Object.values(data).forEach((arr) => arr.forEach((x) => out.push(x)));
  return out;
}

function normalizeFinding(
  data: FindingRow[] | Record<string, FindingRow[]> | undefined
): FindingRow[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  const out: FindingRow[] = [];
  Object.values(data).forEach((arr) => arr.forEach((x) => out.push(x)));
  return out;
}

function normalizeGap(
  data: GapItem[] | Record<string, GapItem[]> | undefined
): GapItem[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  const out: GapItem[] = [];
  Object.values(data).forEach((arr) => arr.forEach((x) => out.push(x)));
  return out;
}

export default function AnalysisStudio() {
  const activeTab          = useStore((s) => s.activeTab);
  const setActiveTab       = useStore((s) => s.setActiveTab);
  const currentMethodology = useStore((s) => s.currentMethodology);
  const currentFindings    = useStore((s) => s.currentFindings);
  const currentGaps        = useStore((s) => s.currentGaps);

  const methods  = normalizeMethodology(
    currentMethodology as MethodologyRow[] | Record<string, MethodologyRow[]>
  );
  const findings = normalizeFinding(
    currentFindings as FindingRow[] | Record<string, FindingRow[]>
  );
  const gaps = normalizeGap(
    currentGaps as GapItem[] | Record<string, GapItem[]>
  );

  const tabs = [
    { id: "methodology"  as const, label: "Methods",    count: methods.length  },
    { id: "findings"     as const, label: "Findings",   count: findings.length },
    { id: "gap_analysis" as const, label: "Gaps",       count: gaps.length     },
  ];

  const hasData = methods.length > 0 || findings.length > 0 || gaps.length > 0;

  return (
    <div className="flex flex-col h-full overflow-hidden">

      {/* Tab bar */}
      <div className="flex border-b border-border shrink-0">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={
              "flex-1 flex items-center justify-center gap-1.5 px-2 py-2.5 text-[11px] font-medium border-b-2 transition-all " +
              (activeTab === tab.id
                ? "border-primary text-primary"
                : "border-transparent text-muted-foreground hover:text-foreground")
            }
          >
            {tab.label}
            {tab.count > 0 && (
              <span
                className={
                  "rounded-full px-1.5 py-0.5 text-[9px] font-bold " +
                  (activeTab === tab.id
                    ? "bg-primary/15 text-primary"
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

        {!hasData && (
          <div className="flex flex-col items-center justify-center h-40 text-center gap-2">
            <span className="text-2xl opacity-20">—</span>
            <p className="text-xs text-muted-foreground max-w-[180px] leading-relaxed">
              Run a methodology query to see results here
            </p>
          </div>
        )}

        {/* Methodology */}
        {activeTab === "methodology" && (
          methods.length === 0
            ? <Empty msg="No methodologies yet. Try: 'What methodology does X use?'" />
            : methods.map((item, i) => (
                <div key={i} className="rounded-lg border border-blue-200 dark:border-blue-800/50 bg-blue-50/50 dark:bg-blue-950/20 p-3">
                  <div className="flex items-start gap-2">
                    <span className="shrink-0 text-[10px] font-bold text-blue-700 dark:text-blue-300 bg-blue-100 dark:bg-blue-900/50 rounded px-1.5 py-0.5 mt-0.5">
                      M{i + 1}
                    </span>
                    <p className="text-sm text-foreground leading-relaxed flex-1">
                      {item.method}
                    </p>
                  </div>
                  {item.paper_id && item.paper_id !== "unknown" && (
                    <div className="mt-1.5 pl-7">
                      <span className="text-[9px] font-semibold bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 rounded px-1.5 py-0.5">
                        {item.paper_id}
                      </span>
                    </div>
                  )}
                </div>
              ))
        )}

        {/* Findings */}
        {activeTab === "findings" && (
          findings.length === 0
            ? <Empty msg="No findings yet. Try: 'What results did X achieve?'" />
            : findings.map((item, i) => (
                <div key={i} className="rounded-lg border border-emerald-200 dark:border-emerald-800/50 bg-emerald-50/50 dark:bg-emerald-950/20 p-3">
                  <div className="flex items-start gap-2">
                    <span className="shrink-0 text-[10px] font-bold text-emerald-700 dark:text-emerald-300 bg-emerald-100 dark:bg-emerald-900/50 rounded px-1.5 py-0.5 mt-0.5">
                      F{i + 1}
                    </span>
                    <p className="text-sm text-foreground leading-relaxed flex-1">
                      {item.finding}
                    </p>
                  </div>
                  {item.paper_id && item.paper_id !== "unknown" && (
                    <div className="mt-1.5 pl-7">
                      <span className="text-[9px] font-semibold bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300 rounded px-1.5 py-0.5">
                        {item.paper_id}
                      </span>
                    </div>
                  )}
                </div>
              ))
        )}

        {/* Gaps */}
        {activeTab === "gap_analysis" && (
          gaps.length === 0
            ? <Empty msg="No gaps found. Try: 'What are the limitations of X?'" />
            : gaps.map((item, i) => (
                <div key={i} className="rounded-lg border border-amber-200 dark:border-amber-800/50 bg-amber-50/50 dark:bg-amber-950/20 p-3">
                  <div className="flex items-start gap-2">
                    <span className="shrink-0 text-[10px] font-bold text-amber-700 dark:text-amber-300 bg-amber-100 dark:bg-amber-900/50 rounded px-1.5 py-0.5 mt-0.5">
                      G{i + 1}
                    </span>
                    <p className="text-sm text-foreground leading-relaxed flex-1">
                      {item.description}
                    </p>
                  </div>
                  {item.paper_id && item.paper_id !== "unknown" && (
                    <div className="mt-1.5 pl-7">
                      <span className="text-[9px] font-semibold bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 rounded px-1.5 py-0.5">
                        {item.paper_id}
                      </span>
                    </div>
                  )}
                </div>
              ))
        )}

      </div>
    </div>
  );
}

function Empty({ msg }: { msg: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center gap-2">
      <span className="text-xl opacity-20">—</span>
      <p className="text-xs text-muted-foreground max-w-[180px] leading-relaxed">
        {msg}
      </p>
    </div>
  );
}