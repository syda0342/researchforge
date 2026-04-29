"use client"

import { useState, useCallback } from "react"
import type { ResearchSession, Message, UploadResponse, QueryRequest, ApiError } from "@/lib/types"

const DEMO_MODE = true
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"

if (typeof window !== "undefined") {
  console.log("[v0] Demo Mode:", DEMO_MODE)
  console.log("[v0] API_BASE_URL configured:", API_BASE_URL)
}

const generateMockSession = (name: string): ResearchSession => ({
  id: `session-${Date.now()}`,
  name,
  createdAt: new Date().toISOString(),
  updatedAt: new Date().toISOString(),
  papers: [],
  messages: [],
  metadata: {
    totalQueries: 0,
    researchFocus: "",
  },
})

const generateMockMessage = (query: string): Message => ({
  id: `msg-${Date.now()}`,
  type: "assistant",
  content: `Mock Response to: "${query}"\n\nThis is a demo response since no backend is connected. Once you connect your backend API, you'll see real AI-generated responses based on your uploaded papers and queries.\n\nSet NEXT_PUBLIC_API_URL to use your actual backend.`,
  timestamp: new Date().toISOString(),
  agentInfo: {
    agentId: "demo-agent",
    agentName: "Demo Agent",
    agentType: "research",
  },
})

interface UseResearchSessionReturn {
  session: ResearchSession | null
  loading: boolean
  error: ApiError | null
  uploadPapers: (files: FileList) => Promise<UploadResponse[]>
  removePaper: (paperId: string) => Promise<void>
  sendQuery: (request: QueryRequest) => Promise<void>
  clearChat: () => Promise<void>
  fetchSession: (sessionId: string) => Promise<void>
  createSession: (name: string) => Promise<string>
}

export function useResearchSession(): UseResearchSessionReturn {
  const [session, setSession] = useState<ResearchSession | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)

  const handleError = useCallback((err: unknown, context = "API Call") => {
    const apiError: ApiError = {
      code: "UNKNOWN_ERROR",
      message: "An unexpected error occurred",
    }

    if (err instanceof Response) {
      apiError.code = `HTTP_${err.status}`
      apiError.message = `HTTP ${err.status}: ${err.statusText}`
    } else if (err instanceof TypeError) {
      if (err.message.includes("fetch")) {
        apiError.code = "NETWORK_ERROR"
        apiError.message = `Cannot connect to API at ${API_BASE_URL}. Ensure backend is running and NEXT_PUBLIC_API_URL is set correctly.`
      } else {
        apiError.message = err.message
      }
    } else if (err instanceof Error) {
      apiError.message = err.message
    }

    setError(apiError)
    console.error(`[Research Session Error - ${context}]`, apiError)
  }, [])

  const uploadPapers = useCallback(
    async (files: FileList): Promise<UploadResponse[]> => {
      if (!session) {
        handleError(new Error("No active session"), "uploadPapers")
        return []
      }

      setLoading(true)
      setError(null)

      try {
        if (DEMO_MODE) {
          await new Promise((resolve) => setTimeout(resolve, 800))

          const results: UploadResponse[] = Array.from(files).map((file, index) => ({
            success: true,
            paperId: `paper-${Date.now()}-${index}`,
            filename: file.name,
            status: "processed",
            message: "Mock upload successful",
          }))

          const newPapers = results
            .filter((r) => r.success && r.paperId)
            .map((r) => ({
              id: r.paperId!,
              filename: r.filename,
              title: r.filename.replace(".pdf", ""),
              authors: "Unknown",
              year: new Date().getFullYear(),
              pages: Math.floor(Math.random() * 50) + 10,
              size: Math.floor(Math.random() * 5000) + 500,
              status: r.status,
              relevance: Math.floor(Math.random() * 100),
              uploadedAt: new Date().toISOString(),
            }))

          setSession((prev) =>
            prev
              ? {
                  ...prev,
                  papers: [...prev.papers, ...newPapers],
                  updatedAt: new Date().toISOString(),
                }
              : null,
          )

          return results
        }

        const formData = new FormData()
        formData.append("sessionId", session.id)

        Array.from(files).forEach((file) => {
          formData.append("files", file)
        })

        const response = await fetch(`${API_BASE_URL}/papers/upload`, {
          method: "POST",
          body: formData,
        })

        if (!response.ok) {
          throw response
        }

        const results: UploadResponse[] = await response.json()

        const newPapers = results
          .filter((r) => r.success && r.paperId)
          .map((r) => ({
            id: r.paperId!,
            filename: r.filename,
            title: r.filename.replace(".pdf", ""),
            authors: "Unknown",
            year: new Date().getFullYear(),
            pages: 0,
            size: 0,
            status: r.status,
            relevance: 0,
            uploadedAt: new Date().toISOString(),
          }))

        setSession((prev) =>
          prev
            ? {
                ...prev,
                papers: [...prev.papers, ...newPapers],
                updatedAt: new Date().toISOString(),
              }
            : null,
        )

        return results
      } catch (err) {
        handleError(err, "uploadPapers")
        return []
      } finally {
        setLoading(false)
      }
    },
    [session, handleError],
  )

  const removePaper = useCallback(
    async (paperId: string) => {
      if (!session) return

      setLoading(true)
      try {
        if (DEMO_MODE) {
          setSession((prev) =>
            prev
              ? {
                  ...prev,
                  papers: prev.papers.filter((p) => p.id !== paperId),
                  updatedAt: new Date().toISOString(),
                }
              : null,
          )
          return
        }

        const response = await fetch(`${API_BASE_URL}/papers/${paperId}`, {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sessionId: session.id }),
        })

        if (!response.ok) throw response

        setSession((prev) =>
          prev
            ? {
                ...prev,
                papers: prev.papers.filter((p) => p.id !== paperId),
                updatedAt: new Date().toISOString(),
              }
            : null,
        )
      } catch (err) {
        handleError(err, "removePaper")
      } finally {
        setLoading(false)
      }
    },
    [session, handleError],
  )

  const sendQuery = useCallback(
    async (request: QueryRequest) => {
      setLoading(true)
      setError(null)

      try {
        if (DEMO_MODE) {
          await new Promise((resolve) => setTimeout(resolve, 1200))

          const message: Message = generateMockMessage(request.query)

          setSession((prev) =>
            prev
              ? {
                  ...prev,
                  messages: [...prev.messages, message],
                  updatedAt: new Date().toISOString(),
                }
              : null,
          )
          return
        }

        const response = await fetch(`${API_BASE_URL}/query`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request),
        })

        if (!response.ok) throw response

        const message: Message = await response.json()

        setSession((prev) =>
          prev
            ? {
                ...prev,
                messages: [...prev.messages, message],
                updatedAt: new Date().toISOString(),
              }
            : null,
        )
      } catch (err) {
        handleError(err, "sendQuery")
      } finally {
        setLoading(false)
      }
    },
    [handleError],
  )

  const clearChat = useCallback(async () => {
    if (!session) return

    setLoading(true)
    try {
      if (DEMO_MODE) {
        setSession((prev) =>
          prev
            ? {
                ...prev,
                messages: [],
                updatedAt: new Date().toISOString(),
              }
            : null,
        )
        return
      }

      const response = await fetch(`${API_BASE_URL}/sessions/${session.id}/messages`, {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
      })

      if (!response.ok) throw response

      setSession((prev) =>
        prev
          ? {
              ...prev,
              messages: [],
              updatedAt: new Date().toISOString(),
            }
          : null,
      )
    } catch (err) {
      handleError(err, "clearChat")
    } finally {
      setLoading(false)
    }
  }, [session, handleError])

  const fetchSession = useCallback(
    async (sessionId: string) => {
      setLoading(true)
      setError(null)

      try {
        const response = await fetch(`${API_BASE_URL}/sessions/${sessionId}`)
        if (!response.ok) throw response

        const data: ResearchSession = await response.json()
        setSession(data)
      } catch (err) {
        handleError(err, "fetchSession")
      } finally {
        setLoading(false)
      }
    },
    [handleError],
  )

  const createSession = useCallback(
    async (name: string): Promise<string> => {
      setLoading(true)
      setError(null)

      try {
        if (DEMO_MODE) {
          const mockSession = generateMockSession(name)
          setSession(mockSession)
          return mockSession.id
        }

        console.log("[v0] Creating session with name:", name, "at", API_BASE_URL)
        const response = await fetch(`${API_BASE_URL}/sessions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name }),
        })

        if (!response.ok) throw response

        const data: ResearchSession = await response.json()
        setSession(data)
        return data.id
      } catch (err) {
        handleError(err, "createSession")
        return ""
      } finally {
        setLoading(false)
      }
    },
    [handleError],
  )

  return {
    session,
    loading,
    error,
    uploadPapers,
    removePaper,
    sendQuery,
    clearChat,
    fetchSession,
    createSession,
  }
}
