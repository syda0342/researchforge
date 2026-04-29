"use client"

import { useCallback, useRef, useEffect } from "react"
import { Upload, FileText, CheckCircle, Loader2, XCircle, Trash2 } from "lucide-react"
import { useStore } from "@/lib/store"
import { uploadPaper, listPapers, deletePaper } from "@/lib/api"
import IndexingProgress from "./indexing-progress"

const ALLOWED_TYPES  = ["application/pdf"]
const MAX_SIZE_BYTES = 50 * 1024 * 1024  // 50 MB

export function SourcesPanel() {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const { papers, indexingProgress, addPaper, removePaper, updateIndexingProgress, clearIndexingProgress } =
    useStore()

  useEffect(() => {
    async function fetchPapers() {
      try {
        const papersList = await listPapers()
        const currentPaperIds = new Set(papers.map(p => p.paper_id))
        papersList.forEach(paper => {
          const paperId = paper.id.toString()
          if (!currentPaperIds.has(paperId)) {
            addPaper({
              paper_id:   paperId,
              filename:   paper.filename,
              title:      paper.title || paper.filename,
              chunks:     0,
              indexed_at: paper.indexed_at || new Date().toISOString(),
              status:     paper.indexed ? "ready" : "queued",
            })
          }
        })
      } catch (error) {
        console.error('[SourcesPanel] Failed to fetch papers:', error)
      }
    }
    if (papers.length === 0) {
      fetchPapers()
    }
  }, [])

  const handleDelete = useCallback(
    async (paperId: string, filename: string) => {
      if (!confirm(`Delete "${filename}"?\n\nThis will remove it from the database and all embeddings.`)) {
        return
      }
      const numericId = parseInt(paperId, 10)
      if (isNaN(numericId)) {
        alert('Cannot delete: paper has an invalid ID. Try refreshing.')
        return
      }
      try {
        await deletePaper(numericId)
        removePaper(paperId)
      } catch (error) {
        alert(`Failed to delete paper: ${error}`)
      }
    },
    [removePaper]
  )

  const handleFileUpload = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return
      if (files.length > 20) {
        alert("Maximum 20 PDFs allowed per session")
        return
      }

      const fileArray = Array.from(files)

      // ── Validate before any upload ────────────────────────────────
      const rejected: string[] = []
      for (const file of fileArray) {
        const isPdf =
          ALLOWED_TYPES.includes(file.type) ||
          file.name.toLowerCase().endsWith(".pdf")

        if (!isPdf) {
          rejected.push(`"${file.name}" — not a PDF (type: ${file.type || "unknown"})`)
          continue
        }
        if (file.size === 0) {
          rejected.push(`"${file.name}" — file is empty`)
          continue
        }
        if (file.size > MAX_SIZE_BYTES) {
          rejected.push(
            `"${file.name}" — too large (${(file.size / 1024 / 1024).toFixed(1)} MB, max 50 MB)`
          )
        }
      }

      if (rejected.length > 0) {
        alert(
          `The following files were rejected:\n\n${rejected.join("\n")}\n\nOnly PDF files under 50 MB are accepted.`
        )
        if (rejected.length === fileArray.length) {
          if (fileInputRef.current) fileInputRef.current.value = ""
          return
        }
      }

      const validFiles = fileArray.filter((file) => {
        const isPdf =
          ALLOWED_TYPES.includes(file.type) ||
          file.name.toLowerCase().endsWith(".pdf")
        return isPdf && file.size > 0 && file.size <= MAX_SIZE_BYTES
      })

      if (validFiles.length === 0) {
        if (fileInputRef.current) fileInputRef.current.value = ""
        return
      }
      // ─────────────────────────────────────────────────────────────

      try {
        for (const file of validFiles) {
          updateIndexingProgress({
            paper_id: file.name,
            filename: file.name,
            status:   "uploading",
            progress: 0,
          })
          const result = await uploadPaper(file)
          updateIndexingProgress({
            paper_id:         result.paper_id.toString(),
            filename:         file.name,
            status:           "complete",
            progress:         100,
            chunks_created:   result.chunks,
            parents_created:  result.parents,
            raptor_summaries: result.raptor,
          })
          addPaper({
            paper_id:   result.paper_id.toString(),
            filename:   file.name,
            title:      (result.metadata.title as string) || file.name.replace(".pdf", ""),
            chunks:     result.chunks,
            indexed_at: new Date().toISOString(),
            status:     "ready",
          })
        }
        clearIndexingProgress()
      } catch (error) {
        clearIndexingProgress()
        const msg = error instanceof Error ? error.message : String(error)
        if (msg.includes("No text could be extracted")) {
          alert(
            `Cannot index this PDF:\n\n${msg}\n\nTip: ResearchForge requires text-based PDFs. Scanned documents, image PDFs, and forms without selectable text are not supported.`
          )
        } else {
          alert(`Upload failed: ${msg}`)
        }
      }
      if (fileInputRef.current) {
        fileInputRef.current.value = ""
      }
    },
    [addPaper, updateIndexingProgress, clearIndexingProgress]
  )

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "ready":
        return <CheckCircle className="w-4 h-4 text-green-500" />
      case "indexing":
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
      case "failed":
        return <XCircle className="w-4 h-4 text-red-500" />
      default:
        return <FileText className="w-4 h-4 text-gray-500" />
    }
  }

  return (
    <div className="h-full flex flex-col bg-[#1a1a1a] min-h-0">
      <div className="p-4 border-b border-gray-800 flex-shrink-0">
        <h2 className="text-lg font-semibold mb-4">Sources</h2>
        <label className="border-2 border-dashed border-gray-700 rounded-lg p-6 flex flex-col items-center justify-center cursor-pointer hover:border-gray-600 transition">
          <Upload className="w-8 h-8 text-gray-400 mb-2" />
          <p className="text-sm text-gray-400 text-center font-medium">
            Drag & drop PDFs here
            <br />
            or click to browse
          </p>
          <p className="text-xs text-gray-500 mt-2">(PDF only · up to 20 files · max 50 MB each)</p>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => handleFileUpload(e.target.files)}
          />
        </label>
      </div>

      {Object.keys(indexingProgress).length > 0 && <IndexingProgress />}

      <div className="flex-1 overflow-y-auto p-4" style={{ minHeight: 0 }}>
        {papers.length === 0 ? (
          <p className="text-sm text-gray-500 text-center mt-8">No papers uploaded yet</p>
        ) : (
          <div className="space-y-2">
            {papers.map((paper) => (
              <div
                key={paper.paper_id}
                className="group p-3 bg-[#2a2a2a] rounded-lg hover:bg-[#333] transition border border-gray-800"
              >
                <div className="flex items-start gap-3">
                  {getStatusIcon(paper.status ?? "queued")}
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">
                      {paper.title ?? paper.filename}
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      {paper.status === "ready" ? "Indexed & Ready" : "Indexing..."}
                    </p>
                  </div>
                  <button
                    onClick={() => handleDelete(paper.paper_id, paper.title ?? paper.filename)}
                    className="opacity-0 group-hover:opacity-100 p-1 hover:bg-red-500/20 rounded transition"
                    title="Delete paper"
                    aria-label={`Delete ${paper.title ?? paper.filename}`}
                  >
                    <Trash2 className="w-4 h-4 text-red-400 hover:text-red-300" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default SourcesPanel