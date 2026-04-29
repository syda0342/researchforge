"""
Answer Generation with Detailed Citations
"""
import re
from typing import List, Dict, Optional
from langchain.schema import Document

try:
    from .client import chat
    from ..retrieval.citation_tracker import CitationTracker
except ImportError:
    try:
        from services.llm.client import chat
        from services.retrieval.citation_tracker import CitationTracker
    except ImportError:
        from llm.client import chat
        from retrieval.citation_tracker import CitationTracker


class AnswerGenerator:

    def __init__(self):
        self.tracker = CitationTracker()

    def generate(
        self,
        question:        str,
        context_docs:    List[Document],
        session_context: Optional[Dict] = None,
        query_type:      str = "simple"
    ) -> Dict:

        if not context_docs:
            return {
                "answer":      "This is not covered in your uploaded papers.",
                "citations":   [],
                "num_sources": 0
            }

        context = self.tracker.format_context_with_citations(context_docs)
        n_docs  = len(context_docs)

        goal           = ""
        recent_queries = ""
        if session_context:
            goal   = session_context.get("inferred_goal") or ""
            recent = session_context.get("turns", [])[-2:]
            if recent:
                recent_queries = "Recent questions: " + " | ".join(
                    t.get("query", "") for t in recent if t.get("query")
                )

        prompt = f"""You are a research assistant helping analyze academic papers.

{f"Session goal: {goal}" if goal else ""}
{recent_queries if recent_queries else ""}

RULES:
- Answer using ONLY the numbered excerpts below.
- Cite sources as [1], [2], [3] matching the excerpt numbers.
- NEVER use a citation number higher than {n_docs} — those excerpts do not exist.
- NEVER cite numbers you see inside the excerpt text itself — those are the paper's own internal references, not yours.
- Be specific — include numbers, names, and technical terms from the excerpts.
- If the excerpts contain relevant information, state it directly and confidently.
- Do NOT say "not explicitly stated" or "can be inferred" — if it is in the text, state it directly.
- Do NOT hedge. If a limitation, method, or finding appears in any excerpt, state it plainly.
- Do NOT add disclaimers like "This is not a direct answer" or "the text does not explicitly mention".
- If and ONLY IF none of the excerpts contain anything relevant, say exactly:
  "This is not covered in your uploaded papers."

Context:
{context}

Question: {question}

Answer (with citations):"""

        try:
            answer = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=800
            )

            used_nums          = self.tracker.extract_citations(answer)
            detailed_citations = self._build_detailed_citations(used_nums, context_docs)

            return {
                "answer":      answer,
                "citations":   detailed_citations,
                "num_sources": len({c.get("source", "?") for c in detailed_citations})
            }

        except Exception as e:
            return {
                "answer":      f"Error generating answer: {e}",
                "citations":   [],
                "num_sources": 0
            }

    def _build_detailed_citations(
        self, citation_nums: List[int], docs: List[Document]
    ) -> List[Dict]:
        detailed = []

        for num in sorted(set(citation_nums)):
            if not (0 < num <= len(docs)):
                continue

            doc  = docs[num - 1]
            meta = doc.metadata

            paper_id   = meta.get("paper_id",   "unknown")
            paper_name = meta.get("paper_name", f"{paper_id}.pdf")
            doc_type   = self._classify_doc(doc)

            # ── Title: always human-readable ──────────────────────────
            raw_title = meta.get("title", "")
            if raw_title and raw_title.strip() and raw_title.strip() != paper_id:
                title = raw_title.strip()
            else:
                # Format paper_id into readable title
                title = paper_id.replace("_", " ").replace("-", " ").title()

            if doc_type == "raptor_summary":
                level = meta.get("level", "")
                title = f"{title} — Summary" if not level else f"{title} — Level {level} Summary"

            if doc_type == "web_result":
                url   = meta.get("url", "")
                title = meta.get("title", "") or (
                    url.split("/")[2] if url and len(url.split("/")) > 2 else "Web source"
                )
                paper_name = url or "web"

            # ── Authors / year ────────────────────────────────────────
            authors = meta.get("authors", "")
            year    = meta.get("year", None)
            if year == 0:
                year = None

            # ── Page ─────────────────────────────────────────────────
            page = meta.get("page", None)
            if page == 0:
                page = None

            # ── Section ──────────────────────────────────────────────
            section = meta.get("section", None)
            if not section:
                section = self._extract_section(doc.page_content)

            # ── Preview — longer for raptor/parent so it's verifiable ─
            preview_len = 500 if doc_type in ("raptor_summary", "parent_chunk") else 300
            preview = (
                doc.page_content[:preview_len] + "…"
                if len(doc.page_content) > preview_len
                else doc.page_content
            )

            # ── Dedup key ─────────────────────────────────────────────
            dedup_key = f"{paper_id}_{doc_type}_{hash(doc.page_content[:80])}"

            detailed.append({
                "id":           num,
                "source":       paper_id,
                "paper_name":   paper_name,
                "title":        title,
                "authors":      authors,
                "year":         year,
                "page":         page,
                "section":      section,
                "text_preview": preview,
                "doc_type":     doc_type,
                "dedup_key":    dedup_key
            })

        return detailed

    def _extract_section(self, text: str) -> Optional[str]:
        patterns = [
            r'^(\d+\.?\d*\s+[A-Z][^\n]{3,40})',
            r'^(Abstract|Introduction|Conclusion|Related Work|'
            r'Methodology|Results|Discussion|Experiments|Background|'
            r'Limitations|Future Work|Evaluation|Training|Architecture)',
        ]
        for line in text[:500].split('\n'):
            line = line.strip()
            if 3 < len(line) < 60:
                for pattern in patterns:
                    m = re.match(pattern, line, re.IGNORECASE)
                    if m:
                        return m.group(1)[:50]
        return None

    def _classify_doc(self, doc: Document) -> str:
        meta = doc.metadata
        if "cluster_id" in meta:
            return "raptor_summary"
        if meta.get("type") == "parent":
            return "parent_chunk"
        if meta.get("doc_type"):
            return meta["doc_type"]
        if "parent_id" in meta:
            return "child_chunk"
        if meta.get("url") or meta.get("crag_fallback"):
            return "web_result"
        return "chunk"