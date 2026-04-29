"use client";

import { useState } from "react";
import type { Citation } from "@/lib/types";

export type { Citation };

interface CitationListProps {
  citations: Citation[];
}

export default function CitationList({ citations }: CitationListProps) {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (!citations || citations.length === 0) {
    return (
      <p className="text-xs text-muted-foreground py-3 text-center">
        No citations for this response.
      </p>
    );
  }

  return (
    <div className="space-y-1.5 mt-3">
      <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide px-0.5 mb-2">
        Sources — {citations.length} cited
      </p>
      {citations.map((cite) => (
        <div
          key={cite.id}
          className="rounded-lg border border-border bg-card/50 overflow-hidden"
        >
          <button
            className="w-full flex items-start gap-2.5 px-3 py-2.5 hover:bg-accent/50 transition-colors text-left"
            onClick={() =>
              setExpanded(expanded === cite.id ? null : cite.id)
            }
          >
            <span className="shrink-0 w-5 h-5 rounded-full bg-primary/10 text-primary text-[10px] font-bold flex items-center justify-center mt-0.5">
              {cite.id}
            </span>

            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium text-foreground truncate leading-snug">
                {cite.title || cite.source}
              </p>
              <div className="flex flex-wrap items-center gap-1 mt-1">
                {cite.authors && (
                  <span className="text-[10px] text-muted-foreground truncate max-w-[160px]">
                    {cite.authors.split(",")[0]}
                    {cite.authors.includes(",") ? " et al." : ""}
                  </span>
                )}
                {cite.year && (
                  <span className="text-[10px] text-muted-foreground">
                    {cite.year}
                  </span>
                )}
                {cite.page && (
                  <span className="text-[10px] font-semibold bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 rounded px-1.5 py-0.5">
                    p.{cite.page}
                  </span>
                )}
                {cite.section && (
                  <span className="text-[10px] font-medium bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300 rounded px-1.5 py-0.5 truncate max-w-[120px]">
                    §{cite.section}
                  </span>
                )}
                <DocTypeBadge docType={cite.doc_type} />
              </div>
            </div>

            <span className="shrink-0 text-[10px] text-muted-foreground mt-1 ml-1">
              {expanded === cite.id ? "▲" : "▼"}
            </span>
          </button>

          {expanded === cite.id && (
            <div className="px-3 pb-3 border-t border-border/50">
              <p className="text-[11px] text-muted-foreground mt-2 leading-relaxed font-mono bg-muted/40 rounded p-2 whitespace-pre-wrap break-words">
                {cite.text_preview}
              </p>
              <p className="text-[9px] text-muted-foreground/60 mt-1.5">
                {cite.paper_name}
              </p>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function DocTypeBadge({ docType }: { docType: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    parent_chunk:   { label: "parent", cls: "bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300" },
    child_chunk:    { label: "chunk",  cls: "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400" },
    raptor_summary: { label: "raptor", cls: "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300" },
    web_result:     { label: "web",    cls: "bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300" },
  };
  const c = map[docType] ?? { label: docType ?? "chunk", cls: "bg-muted text-muted-foreground" };
  return (
    <span className={"text-[9px] font-semibold rounded px-1.5 py-0.5 " + c.cls}>
      {c.label}
    </span>
  );
}