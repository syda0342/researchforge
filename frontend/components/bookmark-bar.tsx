"use client"

import { Bookmark, X } from "lucide-react"
import { useStore } from "@/lib/store"

export default function BookmarkBar() {
  const { bookmarks, removeBookmark } = useStore()

  const handleScroll = (messageId: string) => {
    document
      .getElementById(`message-${messageId}`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" })
  }

  return (
    <div className="border-b border-gray-800 bg-[#111] px-6 py-3 flex-shrink-0">
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 text-xs text-gray-500 whitespace-nowrap">
          <Bookmark className="w-4 h-4" />
          <span className="font-semibold">Bookmarks</span>
        </div>

        {bookmarks.length > 0 ? (
          <div className="flex gap-2 overflow-x-auto flex-1 pb-0.5">
            {bookmarks.map((bookmark) => (
              <div
                key={bookmark.id}
                role="button"
                tabIndex={0}
                onClick={() => handleScroll(bookmark.message_id)}
                onKeyDown={(e) => e.key === "Enter" && handleScroll(bookmark.message_id)}
                className="group flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-purple-600/20 border border-purple-500/50 text-xs text-purple-400 hover:bg-purple-600/30 transition whitespace-nowrap cursor-pointer"
              >
                <span className="truncate max-w-[100px]">{bookmark.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    removeBookmark(bookmark.id)
                  }}
                  className="opacity-0 group-hover:opacity-100 transition hover:text-purple-300"
                  aria-label="Remove bookmark"
                >
                  <X className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-gray-600 flex-1">
            No bookmarks yet. Click the bookmark button on any answer to save it.
          </p>
        )}
      </div>
    </div>
  )
}