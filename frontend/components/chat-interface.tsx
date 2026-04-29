"use client"

import { useState, useRef, useEffect } from "react"
import { Send, Loader2, Trash2, FileDown } from "lucide-react"
import { useStore } from "@/lib/store"
import { sendChatMessage } from "@/lib/api"
import MessageBubble from "./message-bubble"
import BookmarkBar from "./bookmark-bar"
import type { MethodologyRow, FindingRow, GapItem } from "@/lib/types"

function normalizeList<T>(
  data: T[] | Record<string, T[]> | undefined | null
): T[] {
  if (!data) return []
  if (Array.isArray(data)) return data
  if (typeof data === "object") return Object.values(data).flat() as T[]
  return []
}

export function ChatInterface() {
  const [input, setInput]       = useState("")
  const [isLoading, setLoading] = useState(false)

  const messagesEndRef       = useRef<HTMLDivElement>(null)
  const messagesContainerRef = useRef<HTMLDivElement>(null)

  const {
    messages,
    addUserMessage,
    addAssistantMessage,
    autoSwitchTab,
    sessionId,
    clearMessages,
  } = useStore()

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages])

  useEffect(() => {
    const handler = (e: Event) => {
      const q = (e as CustomEvent<string>).detail
      setInput(q)
    }
    window.addEventListener("suggested-query", handler)
    return () => window.removeEventListener("suggested-query", handler)
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isLoading) return

    const query = input.trim()
    setInput("")
    addUserMessage(query)
    setLoading(true)

    try {
      const response = await sendChatMessage(query, sessionId)

      const rag  = response.rag          ?? {}
      const orch = response.orchestrator ?? {}
      const disc = response.discovery    ?? {}

      const methodologies = normalizeList<MethodologyRow>(disc.methodologies)
      const findings      = normalizeList<FindingRow>(disc.findings)
      const gaps          = normalizeList<GapItem>(disc.gaps)
      const suggested     = Array.isArray(disc.suggested_queries)
        ? (disc.suggested_queries as string[])
        : []

      addAssistantMessage(
        rag.answer ?? "No answer returned.",
        orch.query_type ?? "simple",
        {
          citations:         rag.citations ?? [],
          methodologies,
          findings,
          gaps,
          suggested_queries: suggested,
        }
      )

      autoSwitchTab(orch.query_type ?? null)

    } catch (error) {
      console.error("[ChatInterface] Error:", error)
      addAssistantMessage(
        `⚠️ ${error instanceof Error ? error.message : "Failed to get response"}`,
        "invalid",
        {}
      )
    } finally {
      setLoading(false)
    }
  }

  const handleExportReport = () => {
    if (messages.length === 0) return

    const lines: string[] = []
    lines.push("RESEARCHFORGE — RESEARCH REPORT")
    lines.push("Generated: " + new Date().toLocaleString())
    lines.push("Session:   " + sessionId)
    lines.push("=".repeat(60))
    lines.push("")

    messages.forEach((msg) => {
      if (msg.role === "user") {
        lines.push("QUERY")
        lines.push("─".repeat(40))
        lines.push(msg.content)
        lines.push("")
      } else if (msg.role === "assistant" && !msg.isLoading) {
        lines.push("ANSWER")
        lines.push("─".repeat(40))
        // Strip [N] citation markers for clean readable text
        lines.push(msg.content.replace(/\[\d+\]/g, "").trim())
        lines.push("")

        if (msg.citations && msg.citations.length > 0) {
          lines.push("SOURCES CITED")
          msg.citations.forEach((c) => {
            lines.push(`  [${c.id}] ${c.title || c.source}`)
            if (c.authors) lines.push(`       Authors : ${c.authors}`)
            if (c.year)    lines.push(`       Year    : ${c.year}`)
            if (c.page)    lines.push(`       Page    : p.${c.page}`)
            if (c.section) lines.push(`       Section : §${c.section}`)
            if (c.doc_type) lines.push(`       Type    : ${c.doc_type}`)
            if (c.text_preview) {
              const preview = c.text_preview.slice(0, 200).replace(/\n/g, " ")
              lines.push(`       Preview : "${preview}…"`)
            }
          })
          lines.push("")
        }

        if (msg.methodologies && msg.methodologies.length > 0) {
          lines.push("METHODOLOGIES EXTRACTED")
          msg.methodologies.forEach((m, i) => {
            lines.push(`  M${i + 1}. [${m.paper_id}] ${m.method}`)
          })
          lines.push("")
        }

        if (msg.findings && msg.findings.length > 0) {
          lines.push("FINDINGS EXTRACTED")
          msg.findings.forEach((f, i) => {
            lines.push(`  F${i + 1}. [${f.paper_id}] ${f.finding}`)
          })
          lines.push("")
        }

        if (msg.gaps && msg.gaps.length > 0) {
          lines.push("RESEARCH GAPS")
          msg.gaps.forEach((g, i) => {
            lines.push(`  G${i + 1}. [${g.paper_id}] ${g.description}`)
          })
          lines.push("")
        }

        lines.push("=".repeat(60))
        lines.push("")
      }
    })

    const blob = new Blob([lines.join("\n")], { type: "text/plain" })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement("a")
    a.href     = url
    a.download = `researchforge-report-${Date.now()}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="flex-1 flex flex-col bg-[#0a0a0a] min-h-0">
      <BookmarkBar />

      {/* Messages */}
      <div
        ref={messagesContainerRef}
        className="flex-1 overflow-y-auto p-6 space-y-4"
        style={{ minHeight: 0 }}
      >
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-gray-500">
            <div className="w-16 h-16 bg-gradient-to-br from-purple-500 to-blue-600 rounded-2xl flex items-center justify-center mb-4">
              <span className="text-2xl">🤖</span>
            </div>
            <h2 className="text-xl font-semibold mb-2 text-gray-300">
              Research Orchestrator
            </h2>
            <p className="text-sm text-center max-w-md">
              Upload papers in the Sources panel, then ask a research question.
            </p>
            <div className="mt-6 flex flex-wrap gap-2 justify-center">
              {[
                "Compare methodologies across papers",
                "Identify research gaps",
                "What methodology does BERT use?",
                "What results did RoBERTa achieve?",
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => setInput(q)}
                  className="px-4 py-2 bg-[#1a1a1a] hover:bg-[#222] rounded-lg text-sm transition text-gray-400"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((message) => (
              <div key={message.id} id={`message-${message.id}`}>
                <MessageBubble message={message} />
              </div>
            ))}
            {isLoading && (
              <div className="flex items-center gap-3 text-gray-400">
                <Loader2 className="w-5 h-5 animate-spin" />
                <span className="text-sm">Analyzing papers…</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* Input */}
      <div className="border-t border-gray-800 p-4 bg-[#111] flex-shrink-0">
        <form onSubmit={handleSubmit} className="flex gap-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about your papers…"
            disabled={isLoading}
            className="flex-1 bg-[#1a1a1a] border border-gray-700 rounded-lg px-4 py-3 focus:outline-none focus:border-purple-500 transition text-gray-100 placeholder-gray-500"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="px-6 py-3 bg-gradient-to-r from-purple-500 to-blue-600 hover:from-purple-600 hover:to-blue-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg font-medium transition flex items-center gap-2 text-white"
          >
            {isLoading ? (
              <><Loader2 className="w-4 h-4 animate-spin" /> Sending…</>
            ) : (
              <><Send className="w-4 h-4" /> Send</>
            )}
          </button>
        </form>

        <div className="mt-2 text-xs text-gray-600 flex items-center justify-between">
          <span>Press Enter to send</span>
          <div className="flex items-center gap-3">
            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleExportReport}
                className="text-gray-500 hover:text-gray-300 transition flex items-center gap-1"
                title="Export session as report"
              >
                <FileDown className="w-3 h-3" /> Export Report
              </button>
            )}
            {messages.length > 0 && (
              <button
                type="button"
                onClick={clearMessages}
                className="text-gray-500 hover:text-gray-400 transition flex items-center gap-1"
              >
                <Trash2 className="w-3 h-3" /> Clear
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

export default ChatInterface