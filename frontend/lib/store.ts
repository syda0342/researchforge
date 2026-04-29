"use client"

import { create } from "zustand"
import { persist } from "zustand/middleware"
import type {
  Message,
  Bookmark,
  StoredPaper,
  IndexingProgressItem,
  MethodologyRow,
  FindingRow,
  GapItem,
  QueryType,
  Citation,
} from "./types"

interface Store {
  // ── Chat ─────────────────────────────────────
  messages: Message[]
  sessionId: string
  addUserMessage: (content: string) => void
  addAssistantMessage: (
    content: string,
    queryType: QueryType,
    extras: {
      citations?: Citation[]
      methodologies?: MethodologyRow[]
      findings?: FindingRow[]
      gaps?: GapItem[]
      suggested_queries?: string[]
    }
  ) => void
  clearMessages: () => void

  // ── Papers ────────────────────────────────────
  papers: StoredPaper[]
  addPaper: (paper: StoredPaper) => void
  removePaper: (paperId: string) => void

  // ── Indexing ──────────────────────────────────
  indexingProgress: Record<string, IndexingProgressItem>
  updateIndexingProgress: (item: IndexingProgressItem) => void
  clearIndexingProgress: () => void

  // ── Bookmarks ─────────────────────────────────
  bookmarks: Bookmark[]
  addBookmark: (bookmark: Bookmark) => void
  removeBookmark: (bookmarkId: string) => void

  // ── Analysis Studio ───────────────────────────
  activeTab: "methodology" | "findings" | "gap_analysis"
  setActiveTab: (tab: "methodology" | "findings" | "gap_analysis") => void
  autoSwitchTab: (queryType: QueryType) => void
  currentMethodology: MethodologyRow[]
  currentFindings: FindingRow[]
  currentGaps: GapItem[]
  currentSuggestedQueries: string[]
  currentQueryType: QueryType
}

export const useStore = create<Store>()(
  persist(
    (set) => ({
      // ── Chat ────────────────────────────────────────────────────────
      messages: [],
      sessionId: crypto.randomUUID(),

      addUserMessage: (content) =>
        set((state) => ({
          messages: [
            ...state.messages,
            {
              id: crypto.randomUUID(),
              role: "user" as const,
              content,
              timestamp: new Date(),
            },
          ],
        })),

      addAssistantMessage: (content, queryType, extras) => {
        const msg: Message = {
          id: crypto.randomUUID(),
          role: "assistant",
          content,
          query_type:        queryType,
          citations:         extras.citations         ?? [],
          methodologies:     extras.methodologies     ?? [],
          findings:          extras.findings          ?? [],
          gaps:              extras.gaps              ?? [],
          suggested_queries: extras.suggested_queries ?? [],
          timestamp: new Date(),
        }

        set((state) => ({
          messages: [...state.messages, msg],
          currentQueryType: queryType,

          currentMethodology:      extras.methodologies     ?? [],
          currentFindings:         extras.findings          ?? [],
          currentGaps:             extras.gaps              ?? [],
          currentSuggestedQueries: extras.suggested_queries ?? [],
        }))
      },

      clearMessages: () =>
        set({
          messages: [],
          sessionId: crypto.randomUUID(),
          currentMethodology: [],
          currentFindings: [],
          currentGaps: [],
          currentSuggestedQueries: [],
          currentQueryType: null,
        }),

      // ── Papers ──────────────────────────────────────────────────────
      papers: [],

      addPaper: (paper) =>
        set((state) => {
          if (state.papers.some((p) => p.paper_id === paper.paper_id))
            return state
          return { papers: [...state.papers, paper] }
        }),

      removePaper: (paperId) =>
        set((state) => ({
          papers: state.papers.filter((p) => p.paper_id !== paperId),
        })),

      // ── Indexing ────────────────────────────────────────────────────
      indexingProgress: {},

      updateIndexingProgress: (item) =>
        set((state) => ({
          indexingProgress: {
            ...state.indexingProgress,
            [item.filename]: item,
          },
        })),

      clearIndexingProgress: () => set({ indexingProgress: {} }),

      // ── Bookmarks ───────────────────────────────────────────────────
      bookmarks: [],

      addBookmark: (bookmark) =>
        set((state) => ({ bookmarks: [...state.bookmarks, bookmark] })),

      removeBookmark: (id) =>
        set((state) => ({
          bookmarks: state.bookmarks.filter((b) => b.id !== id),
        })),

      // ── Analysis Studio ─────────────────────────────────────────────
      activeTab: "methodology",
      currentMethodology: [],
      currentFindings: [],
      currentGaps: [],
      currentSuggestedQueries: [],
      currentQueryType: null,

      setActiveTab: (tab) => set({ activeTab: tab }),

      autoSwitchTab: (queryType) => {
        if (queryType === "methodology" || queryType === "comparison") {
          set({ activeTab: "methodology" })
        } else if (queryType === "findings") {
          set({ activeTab: "findings" })
        } else if (queryType === "gap_analysis") {
          set({ activeTab: "gap_analysis" })
        }
        // greeting / invalid / general / simple → keep current tab
      },
    }),
    {
      name: "research-orchestrator-store",
      partialize: (state) => ({
        sessionId: state.sessionId,
        papers:    state.papers,
        bookmarks: state.bookmarks,
      }),
    }
  )
)