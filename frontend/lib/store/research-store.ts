import { create } from "zustand"
import type { Bookmark } from "@/lib/types"

interface ResearchStore {
  selectedPaperIds: string[]
  queryType: "general" | "methodology" | "findings" | "gap_analysis"
  bookmarks: Bookmark[]
  highlightedCitationId: string | null
  activeStudioTab: "methodology" | "findings" | "gaps"

  // Actions
  togglePaperSelection: (paperId: string) => void
  setSelectedPapers: (ids: string[]) => void
  setQueryType: (type: "general" | "methodology" | "findings" | "gap_analysis") => void
  clearSelection: () => void
  addBookmark: (bookmark: Bookmark) => void
  removeBookmark: (bookmarkId: string) => void
  setHighlightedCitation: (citationId: string | null) => void
  setActiveStudioTab: (tab: "methodology" | "findings" | "gaps") => void
  autoSwitchStudioTab: (queryType?: string) => void
  loadBookmarksFromStorage: () => void
}

export const useResearchStore = create<ResearchStore>((set) => ({
  selectedPaperIds: [],
  queryType: "general",
  bookmarks: [],
  highlightedCitationId: null,
  activeStudioTab: "findings",

  togglePaperSelection: (paperId: string) =>
    set((state) => ({
      selectedPaperIds: state.selectedPaperIds.includes(paperId)
        ? state.selectedPaperIds.filter((id) => id !== paperId)
        : [...state.selectedPaperIds, paperId],
    })),

  setSelectedPapers: (ids: string[]) => set({ selectedPaperIds: ids }),

  setQueryType: (type) => set({ queryType: type }),

  clearSelection: () => set({ selectedPaperIds: [], queryType: "general" }),

  addBookmark: (bookmark: Bookmark) =>
    set((state) => {
      const updated = [...state.bookmarks, bookmark]
      if (typeof window !== "undefined") {
        localStorage.setItem("research-bookmarks", JSON.stringify(updated))
      }
      return { bookmarks: updated }
    }),

  removeBookmark: (bookmarkId: string) =>
    set((state) => {
      const updated = state.bookmarks.filter((b) => b.id !== bookmarkId)
      if (typeof window !== "undefined") {
        localStorage.setItem("research-bookmarks", JSON.stringify(updated))
      }
      return { bookmarks: updated }
    }),

  setHighlightedCitation: (citationId: string | null) => set({ highlightedCitationId: citationId }),

  setActiveStudioTab: (tab) => set({ activeStudioTab: tab }),

  autoSwitchStudioTab: (queryType?: string) => {
    if (!queryType) return
    if (queryType === "methodology") set({ activeStudioTab: "methodology" })
    else if (queryType === "gap_analysis") set({ activeStudioTab: "gaps" })
    else if (queryType === "comparison" || queryType === "findings")
      set({ activeStudioTab: "findings" })
  },

  loadBookmarksFromStorage: () => {
    if (typeof window !== "undefined") {
      const stored = localStorage.getItem("research-bookmarks")
      if (stored) {
        set({ bookmarks: JSON.parse(stored) })
      }
    }
  },
}))
