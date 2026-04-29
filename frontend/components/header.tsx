"use client"

import { Settings } from "lucide-react"
import type { ResearchSession, ApiError } from "@/lib/types"

interface HeaderProps {
  session: ResearchSession
  error: ApiError | null
}

export function Header({ session, error }: HeaderProps) {
  return (
    <header className="sticky top-0 z-50 flex h-16 items-center justify-between border-b border-gray-800 bg-[#141414] px-6 backdrop-blur-sm">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-purple-600">
          🧠
        </div>
        <div>
          <h1 className="text-lg font-bold">Research Orchestrator</h1>
          <p className="text-xs text-gray-500">Multi-Agent AI Assistant</p>
        </div>
      </div>

      <div className="flex items-center gap-4">
        {error && (
          <div className="flex items-center gap-2 rounded-lg bg-red-500/10 px-3 py-1.5">
            <span className="text-xs text-red-400">{error.message}</span>
          </div>
        )}

        <div className="flex items-center gap-2 rounded-full bg-gray-800/50 px-3 py-1.5">
          <span className="text-sm">🤖</span>
          <span className="text-sm font-medium">Researcher</span>
          <div className="h-2 w-2 rounded-full bg-green-500 animate-pulse" />
          <span className="text-xs text-gray-400">READY</span>
        </div>

        <button className="rounded-lg p-2 transition-colors hover:bg-gray-800">
          <Settings size={20} className="text-gray-400" />
        </button>

        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-blue-600 text-sm font-semibold">U</div>
      </div>
    </header>
  )
}
