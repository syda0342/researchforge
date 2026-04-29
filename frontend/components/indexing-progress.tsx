"use client"

import { useStore } from "@/lib/store"

export default function IndexingProgress() {
  const indexingProgress = useStore((state) => state.indexingProgress)

  const progressArray = Object.values(indexingProgress)
  const totalProgress = Math.round(
    progressArray.reduce((sum, p) => sum + p.progress, 0) / progressArray.length
  )
  const totalChunks = progressArray.reduce((sum, p) => sum + (p.chunks_created || 0), 0)

  return (
    <div className="border-t border-gray-800 bg-[#2a2a2a] p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-100">Indexing Progress</h3>
        <span className="text-sm font-medium text-blue-400">{totalProgress}%</span>
      </div>

      <div className="w-full h-2 bg-gray-800 rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-blue-500 to-purple-600 transition-all duration-300"
          style={{ width: `${totalProgress}%` }}
        />
      </div>

      <div className="space-y-2">
        {progressArray.map((progress) => (
          <div key={progress.paper_id} className="flex items-center gap-3 text-xs">
            <span className="flex-1 text-gray-400 truncate">{progress.filename}</span>
            <div className="flex items-center gap-2">
              <div className="w-16 h-1 bg-gray-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 transition-all duration-200"
                  style={{ width: `${progress.progress}%` }}
                />
              </div>
              <span className="w-10 text-right text-gray-500">{progress.progress}%</span>
            </div>
          </div>
        ))}
      </div>

      {totalChunks > 0 && (
        <div className="text-xs text-gray-500 pt-2 border-t border-gray-700">
          {totalChunks} chunks created
        </div>
      )}
    </div>
  )
}
