"use client"

import { useState } from "react"
import type { Message, Citation } from "@/lib/types"

export default function MessageBubble({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end mb-4">
        <div className="max-w-[75%] rounded-2xl rounded-tr-sm bg-primary text-primary-foreground px-4 py-3 text-sm leading-relaxed">
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div className="flex justify-start mb-4">
      <div className="max-w-[85%] w-full">

        {/* Label */}
        <div className="flex items-center gap-2 mb-1.5">
          <span className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wide">
            ResearchForge
          </span>
          {message.query_type &&
            message.query_type !== "simple" &&
            message.query_type !== "greeting" &&
            message.query_type !== "invalid" && (
              <QueryBadge qtype={message.query_type} />
            )}
        </div>

        {/* Answer */}
        <div className="rounded-2xl rounded-tl-sm bg-card border border-border px-4 py-3 text-sm leading-relaxed">
          {message.isLoading
            ? <LoadingDots />
            : <AnswerText content={message.content} />
          }
        </div>

        {/* Citations */}
        {!message.isLoading &&
          message.query_type !== "greeting" &&
          message.query_type !== "invalid" &&
          message.citations &&
          message.citations.length > 0 && (
            <CitationCards citations={message.citations} />
          )}
      </div>
    </div>
  )
}

function CitationCards({ citations }: { citations: Citation[] }) {
  const [expanded, setExpanded] = useState<number | null>(null)

  // Deduplicate: same paper + same doc_type + same chunk start
  const seen    = new Set<string>()
  const deduped = citations.filter((c) => {
    const key = `${c.source}_${c.doc_type}_${(c.text_preview ?? "").slice(0, 60)}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })

  return (
    <div className="mt-3 space-y-1.5">
      <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide mb-2">
        Sources — {deduped.length} cited
      </p>

      {deduped.map((cite, idx) => {
        const isOpen   = expanded === idx
        const isWeb    = cite.doc_type === "web_result"
        const isRaptor = cite.doc_type === "raptor_summary"
        const isParent = cite.doc_type === "parent_chunk"

        return (
          <div
            key={idx}
            className="rounded-lg border border-border bg-card/60 overflow-hidden"
          >
            {/* Header */}
            <button
              className="w-full flex items-start gap-2.5 px-3 py-2.5 hover:bg-accent/50 transition-colors text-left"
              onClick={() => setExpanded(isOpen ? null : idx)}
            >
              <span className="shrink-0 w-5 h-5 rounded-full bg-primary/10 text-primary text-[10px] font-bold flex items-center justify-center mt-0.5">
                {cite.id}
              </span>

              <div className="flex-1 min-w-0">
                <p className="text-xs font-medium text-foreground truncate">
                  {cite.title || cite.source}
                </p>
                <div className="flex flex-wrap items-center gap-1 mt-1">
                  {cite.authors && (
                    <span className="text-[10px] text-muted-foreground truncate max-w-[140px]">
                      {cite.authors.split(",")[0].trim()}
                      {cite.authors.includes(",") ? " et al." : ""}
                    </span>
                  )}
                  {cite.year && (
                    <span className="text-[10px] text-muted-foreground">
                      · {cite.year}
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
                  <DocBadge docType={cite.doc_type} />
                </div>
              </div>

              <span className="text-[10px] text-muted-foreground shrink-0 mt-1">
                {isOpen ? "▲" : "▼"}
              </span>
            </button>

            {/* Expanded body */}
            {isOpen && (
              <div className="px-3 pb-3 border-t border-border/50">

                {/* Scrollable preview — maxHeight so long RAPTOR nodes don't push layout */}
                <div
                  className="mt-2 text-[11px] text-muted-foreground leading-relaxed font-mono bg-muted/40 rounded p-2.5 whitespace-pre-wrap break-words overflow-y-auto"
                  style={{ maxHeight: "280px" }}
                >
                  {cite.text_preview || "No preview available."}
                </div>

                {/* Footer */}
                <div className="flex items-start justify-between mt-2 gap-2">
                  <div className="flex flex-col gap-0.5">
                    <span className="text-[9px] text-muted-foreground/50">
                      {cite.paper_name}
                    </span>
                    {isRaptor && (
                      <span className="text-[9px] text-amber-600 dark:text-amber-400">
                        RAPTOR hierarchical summary node
                      </span>
                    )}
                    {isParent && (
                      <span className="text-[9px] text-green-600 dark:text-green-400">
                        Parent chunk — full passage
                      </span>
                    )}
                    {cite.page && (
                      <span className="text-[9px] text-muted-foreground/50">
                        Page {cite.page}{cite.section ? ` · ${cite.section}` : ""}
                      </span>
                    )}
                  </div>

                  {/* Web: open source link */}
                  {isWeb && cite.paper_name?.startsWith("http") && (
                    <a
                      href={cite.paper_name}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="shrink-0 text-[10px] text-blue-500 hover:text-blue-400 hover:underline font-medium"
                      onClick={(e) => e.stopPropagation()}
                    >
                      Open source ↗
                    </a>
                  )}
                </div>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

function AnswerText({ content }: { content: string }) {
  const parts = content.split(/(\[\d+\])/g)
  return (
    <span>
      {parts.map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/)
        if (m) {
          return (
            <span
              key={i}
              title={`Source ${m[1]}`}
              className="inline-flex items-center justify-center w-5 h-5 text-[10px] font-bold rounded-full bg-primary/10 text-primary mx-0.5 align-middle cursor-default"
            >
              {m[1]}
            </span>
          )
        }
        return <span key={i}>{part}</span>
      })}
    </span>
  )
}

function LoadingDots() {
  return (
    <div className="flex items-center gap-1 h-5">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="w-1.5 h-1.5 rounded-full bg-muted-foreground/40 animate-bounce"
          style={{ animationDelay: `${i * 150}ms` }}
        />
      ))}
    </div>
  )
}

function QueryBadge({ qtype }: { qtype: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    methodology:  { label: "Methods",  cls: "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300" },
    findings:     { label: "Findings", cls: "bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300" },
    gap_analysis: { label: "Gaps",     cls: "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300" },
    comparison:   { label: "Compare",  cls: "bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300" },
    general:      { label: "Web",      cls: "bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300" },
  }
  const c = map[qtype] ?? { label: qtype, cls: "bg-muted text-muted-foreground" }
  return (
    <span className={"text-[9px] font-bold rounded-full px-2 py-0.5 " + c.cls}>
      {c.label}
    </span>
  )
}

function DocBadge({ docType }: { docType: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    parent_chunk:   { label: "parent", cls: "bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300" },
    child_chunk:    { label: "chunk",  cls: "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400" },
    chunk:          { label: "chunk",  cls: "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400" },
    raptor_summary: { label: "raptor", cls: "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300" },
    web_result:     { label: "web",    cls: "bg-sky-100 dark:bg-sky-900/40 text-sky-700 dark:text-sky-300" },
  }
  const c = map[docType] ?? { label: docType ?? "chunk", cls: "bg-muted text-muted-foreground" }
  return (
    <span className={"text-[9px] font-semibold rounded px-1.5 py-0.5 " + c.cls}>
      {c.label}
    </span>
  )
}