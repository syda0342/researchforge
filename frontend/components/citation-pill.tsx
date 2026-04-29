// components/citation-pill.tsx
"use client"

interface CitationPillProps {
  citationNumber: number
}

export default function CitationPill({ citationNumber }: CitationPillProps) {
  return (
    <span className="inline-flex items-center justify-center min-w-[28px] h-6 rounded-full bg-purple-600/20 border border-purple-500/50 text-xs font-semibold text-purple-400 hover:bg-purple-600/30 transition px-2 cursor-default select-none">
      [{citationNumber}]
    </span>
  )
}
