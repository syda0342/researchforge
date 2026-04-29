"use client"

import { useEffect, useState } from "react"
import { useResearchSession } from "@/lib/hooks/use-research-session"
import { Header } from "./header"
import { SourcesPanel } from "./sources-panel"
import { ChatInterface } from "./chat-interface"
import { StudioPanel } from "./studio-panel"

export function ResearchOrchestrator() {
  const { session, loading, error, createSession } = useResearchSession()
  const [initialized, setInitialized] = useState(false)

  useEffect(() => {
    if (!initialized && !session) {
      createSession("Default Research Session").then(() => {
        setInitialized(true)
      })
    }
  }, [initialized, session, createSession])

  if (error && !session) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-[#0a0a0a]">
        <div className="max-w-md text-center">
          <div className="mb-4 text-4xl">Connection Error</div>
          <h1 className="mb-2 text-xl font-semibold text-gray-100">Backend Not Available</h1>
          <p className="mb-4 text-sm text-gray-400">{error.message}</p>
          <p className="text-xs text-gray-500">
            Running in demo mode. Upload papers and send queries to test the UI locally.
          </p>
        </div>
      </div>
    )
  }

  if (!session || loading) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-[#0a0a0a]">
        <div className="text-center">
          <div className="mb-4 text-4xl">Initializing Research Orchestrator...</div>
          <p className="text-gray-400">Setting up your research session</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex h-screen flex-col bg-[#0a0a0a] text-gray-100">
      <Header session={session} error={error} />
      <div className="flex flex-1 overflow-hidden">
        <SourcesPanel papers={session.papers} />
        <ChatInterface messages={session.messages} papers={session.papers} />
        <StudioPanel />
      </div>
    </div>
  )
}
