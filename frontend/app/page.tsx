"use client"

import { useEffect, useState } from "react"
import { useStore } from "@/lib/store"
import { checkHealth } from "@/lib/api"
import ChatInterface from "@/components/chat-interface"
import AnalysisStudio from "@/components/analysis-studio"
import SourcesPanel from "@/components/sources-panel"

export default function HomePage() {
  const sessionId = useStore((state) => state.sessionId)
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
    checkHealth().catch(() => {
      // Backend not ready — silently ignore, SourcesPanel shows status
    })
  }, [])

  return (
    <div className="h-screen flex flex-col bg-[#0f0f0f] text-gray-100 overflow-hidden">

      {/* Header */}
      <header className="h-14 border-b border-gray-800 flex items-center px-6 bg-[#111] flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-gradient-to-br from-purple-500 to-blue-600 rounded-lg flex items-center justify-center">
            <span className="text-white font-bold text-sm">RO</span>
          </div>
          <h1 className="text-lg font-semibold">Research Orchestrator</h1>
          <span className="text-xs text-gray-500 ml-2 hidden sm:inline">
            Multi-Agent RAG Assistant
          </span>
        </div>
        <div className="ml-auto flex items-center gap-4">
          {mounted && (
            <span className="text-xs text-gray-500">
              Session: {sessionId.slice(0, 8)}
            </span>
          )}
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
            <span className="text-xs text-gray-400">Live</span>
          </div>
        </div>
      </header>

      {/* 3-Column Layout */}
      <div className="flex-1 flex overflow-hidden min-h-0">

        {/* Left: Sources Panel */}
        <div className="w-80 border-r border-gray-800 overflow-hidden flex-shrink-0">
          <SourcesPanel />
        </div>

        {/* Center: Chat */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">
          <ChatInterface />
        </div>

        {/* Right: Analysis Studio */}
        <div className="w-96 overflow-hidden flex-shrink-0">
          <AnalysisStudio />
        </div>

      </div>
    </div>
  )
}