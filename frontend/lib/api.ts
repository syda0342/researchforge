import type { ChatResponse, HealthStatus, ApiPaper, UploadResult, Stats } from "./types"

const API_BASE = "http://localhost:8001"

export async function sendChatMessage(
  query: string,
  sessionId: string
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, session_id: sessionId }),
  })
  if (!response.ok) {
    throw new Error(`Chat failed: ${response.statusText}`)
  }
  const data = await response.json()
  if (data.error) throw new Error(data.error)
  return data as ChatResponse
}

export async function checkHealth(): Promise<HealthStatus> {
  try {
    const response = await fetch(`${API_BASE}/health`)
    if (!response.ok)
      return { status: "error", postgres: "unavailable", rag: false, agents: "unavailable" }
    return response.json()
  } catch {
    return { status: "error", postgres: "unavailable", rag: false, agents: "unavailable" }
  }
}

export async function uploadPaper(file: File): Promise<UploadResult> {
  const formData = new FormData()
  formData.append("file", file)
  const response = await fetch(`${API_BASE}/papers/upload`, {
    method: "POST",
    body: formData,
  })
  if (!response.ok) {
    let errorDetail = response.statusText
    try {
      const errJson = await response.json()
      errorDetail = errJson.detail || errJson.error || errorDetail
    } catch { /* ignore */ }
    throw new Error(`Upload failed: ${errorDetail}`)
  }
  return response.json()
}

export async function listPapers(): Promise<ApiPaper[]> {
  const response = await fetch(`${API_BASE}/papers`)
  if (!response.ok)
    throw new Error(`Failed to list papers: ${response.statusText}`)
  return response.json()
}

export async function deletePaper(paperId: number): Promise<void> {
  const response = await fetch(`${API_BASE}/papers/${paperId}`, {
    method: "DELETE",
  })
  if (!response.ok) {
    let errorDetail = response.statusText
    try {
      const errJson = await response.json()
      errorDetail = errJson.detail || errJson.error || errorDetail
    } catch { /* ignore */ }
    throw new Error(`Delete failed: ${errorDetail}`)
  }
}

export async function getStats(): Promise<Stats> {
  try {
    const response = await fetch(`${API_BASE}/stats`)
    if (!response.ok)
      return { chunks: 0, parents: 0, raptor: 0, images: 0, tables: 0 }
    return response.json()
  } catch {
    return { chunks: 0, parents: 0, raptor: 0, images: 0, tables: 0 }
  }
}