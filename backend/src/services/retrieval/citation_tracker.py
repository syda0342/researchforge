"""
Citation Tracking: Strips internal paper refs ([35]) to prevent bleed-through.
"""
import re
from typing import List, Dict, Optional
from langchain.schema import Document


class CitationTracker:

    # Strips [17], [2,3], [1-4] that appear inside chunk text
    _INTERNAL_REF = re.compile(r'\[\d+(?:[,\-]\s*\d+)*\]')
    _MULTI_SPACE  = re.compile(r' {2,}')

    def format_context_with_citations(self, docs: List[Document]) -> str:
        """Number each doc [1]..[N], strip internal refs from text."""
        context = ""
        for i, doc in enumerate(docs, start=1):
            meta     = doc.metadata
            paper    = meta.get("paper_name", "Unknown")
            page     = meta.get("page", None)
            section  = meta.get("section", None)
            title    = meta.get("title", "")
            paper_id = meta.get("paper_id", "")
            doc_type = meta.get("doc_type", "")
            url      = meta.get("url", "")

            # Build readable source label
            if title and title.strip() and title.strip() != paper_id:
                label = title.strip()[:60]
            else:
                label = paper_id.replace("_", " ").replace("-", " ").title() if paper_id else paper

            # Append location parts
            loc_parts = []
            if page:
                loc_parts.append(f"p.{page}")
            if section:
                loc_parts.append(f"§{section}")

            # RAPTOR: show level so LLM knows it's a summary node
            if doc_type == "raptor_summary":
                level = meta.get("level", "")
                loc_parts.append(
                    f"[RAPTOR Level {level} Summary]" if level
                    else "[RAPTOR Summary]"
                )

            # Web results
            if url:
                loc_parts.append(f"[web: {url[:60]}]")

            loc   = " | ".join(loc_parts) if loc_parts else ""
            label = f"{label} — {loc}" if loc else label

            # Strip paper-internal refs so LLM never cites [35] from chunk text
            clean = self._INTERNAL_REF.sub('', doc.page_content)
            clean = self._MULTI_SPACE.sub(' ', clean).strip()

            context += f"[{i}] {clean}\n"
            context += f"    Source: {label}\n\n"

        return context

    def extract_citations(self, answer: str) -> List[int]:
        """Extract citation numbers [1]..[50] from answer."""
        nums = re.findall(r'\[(\d+)\]', answer)
        return [int(n) for n in nums if 1 <= int(n) <= 50]