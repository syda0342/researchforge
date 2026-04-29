"""
Discovery Agent: Type-aware structured extraction.
Always returns flat List[Dict]. Only extracts what IS present, never negatives.
"""
import uuid
from typing import List, Dict
from langsmith import traceable

try:
    from ..llm.client import chat
except ImportError:
    from services.llm.client import chat


class DiscoveryAgent:

    def __init__(self):
        self.run_id = str(uuid.uuid4())

    @traceable(
        name="Discovery Analysis",
        run_type="chain",
        tags=["agent", "discovery"],
        metadata={"agent": "discovery"}
    )
    def analyze(
        self,
        rag_result: Dict,
        paper_registry: List[Dict],
        query_type: str
    ) -> Dict:
        answer      = rag_result.get("answer", "")
        citations   = rag_result.get("citations", [])
        papers_used = rag_result.get("papers_used", [])

        # If answer is empty or error, return empty
        if not answer or len(answer) < 20 or "error" in answer.lower()[:30]:
            return {
                "methodologies":     [],
                "findings":          [],
                "gaps":              [],
                "suggested_queries": []
            }

        citation_text = self._build_citation_context(citations)

        # Determine primary paper
        primary_paper_id = "unknown"
        if papers_used:
            p = papers_used[0]
            if isinstance(p, dict):
                primary_paper_id = (
                    p.get("source") or p.get("paper_id") or p.get("id") or "unknown"
                )
            elif isinstance(p, str):
                primary_paper_id = p

        methodologies: List[Dict] = []
        findings:      List[Dict] = []
        gaps:          List[Dict] = []

        if query_type in ["methodology", "comparison", "simple"]:
            methodologies = self._extract_methodologies(answer, citation_text, primary_paper_id)

        if query_type in ["findings", "comparison"]:
            findings = self._extract_findings(answer, citation_text, primary_paper_id)

        if query_type in ["gap_analysis", "comparison"]:
            gaps = self._identify_gaps(answer, citation_text, primary_paper_id)

        # Filter out extraction failures
        methodologies = [m for m in methodologies if self._is_valid_method(m.get("method", ""))]
        findings      = [f for f in findings      if self._is_valid_finding(f.get("finding", ""))]
        gaps          = [g for g in gaps          if self._is_valid_gap(g.get("description", ""))]

        suggested_queries = self._suggest_followups(query_type, answer)

        print(
            f"  📊 Discovery: {len(methodologies)} methods | "
            f"{len(findings)} findings | {len(gaps)} gaps"
        )

        return {
            "methodologies":     methodologies,
            "findings":          findings,
            "gaps":              gaps,
            "suggested_queries": suggested_queries
        }

    def _is_valid_method(self, text: str) -> bool:
        """Reject negatives and vague non-answers."""
        if not text or len(text) < 10:
            return False
        bad_starts = [
            "no ", "not ", "none", "there is no", "there are no",
            "no specific", "no concrete", "no other", "no mention",
            "not mentioned", "not explicitly", "not described",
            "is not", "are not", "does not", "cannot"
        ]
        tl = text.lower().strip()
        return not any(tl.startswith(b) for b in bad_starts)

    def _is_valid_finding(self, text: str) -> bool:
        if not text or len(text) < 10:
            return False
        bad_starts = [
            "no ", "not ", "none", "there is no", "no specific",
            "no concrete", "not mentioned", "not explicitly"
        ]
        tl = text.lower().strip()
        return not any(tl.startswith(b) for b in bad_starts)

    def _is_valid_gap(self, text: str) -> bool:
        if not text or len(text) < 10:
            return False
        # Gaps can start with "cannot" or "does not" — these ARE valid
        return True

    def _build_citation_context(self, citations: List[Dict]) -> str:
        parts = []
        for cite in citations[:5]:
            if isinstance(cite, dict) and "text_preview" in cite:
                parts.append(cite["text_preview"])
        return "\n\n".join(parts)

    def _extract_methodologies(
        self, answer: str, context: str, paper_id: str
    ) -> List[Dict]:
        prompt = f"""Extract specific methodologies from this research text.

TEXT:
{answer[:1500]}

ADDITIONAL CONTEXT:
{context[:600]}

STRICT RULES — read carefully before extracting:
1. ONLY extract methods that are EXPLICITLY described as being USED in this paper
2. Every item must describe something that IS done, not something that is NOT done
3. NEVER start an item with "No", "Not", "No specific", "No mention", "not mentioned", "not explicitly"
4. If you cannot find a concrete method, return NONE — do not invent or say what's missing
5. Each item should be a complete, self-contained description

GOOD examples (copy this style):
- Masked Language Modeling: randomly replace 15% of tokens with [MASK] and predict original
- Knowledge distillation from a 12-layer BERT teacher to a 6-layer student network
- Adam optimizer with learning rate 1e-4, linear warmup over 10,000 steps
- Byte-pair encoding tokenizer with 50,265 vocabulary size

BAD examples (never return these):
- Adam optimizer is not mentioned in the text
- No specific hyperparameters are provided
- Not explicitly stated in the excerpts
- No other methods are mentioned

Format: one item per line starting with "- "
Maximum 5 items.
If no concrete methods found: return exactly NONE"""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.1, max_tokens=500
            )
            if not response or response.strip().upper() == "NONE":
                return []
            items = []
            for line in response.strip().split('\n'):
                line = line.strip()
                if line.startswith('- '):
                    text = line[2:].strip()
                    if text and len(text) > 10:
                        items.append({
                            "method":   text,
                            "paper_id": paper_id,
                            "citation": 1
                        })
            return items[:5]
        except Exception as e:
            print(f"⚠️ Methodology extraction failed: {e}")
            return []

    def _extract_findings(
        self, answer: str, context: str, paper_id: str
    ) -> List[Dict]:
        prompt = f"""Extract concrete research findings with numbers or comparisons from this text.

TEXT:
{answer[:1500]}

ADDITIONAL CONTEXT:
{context[:600]}

STRICT RULES:
1. ONLY extract findings that contain actual numbers, percentages, or concrete comparisons
2. NEVER return vague statements without numbers
3. NEVER start with "No", "Not", "No specific", "Not mentioned"
4. If no concrete metrics exist: return exactly NONE

GOOD examples:
- RoBERTa achieves 90.8 average on GLUE benchmark, surpassing BERT-large by 2.2 points
- DistilBERT retains 97% of BERT's performance with 40% fewer parameters and 60% faster inference
- Model achieves 96.8 on QNLI and 93.0 on SST-2

BAD examples (never return):
- The model performs well on benchmarks
- Results are not explicitly mentioned
- No specific numbers are provided

Format: one item per line starting with "- "
Maximum 5 items.
If no concrete findings with numbers: return exactly NONE"""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.1, max_tokens=500
            )
            if not response or response.strip().upper() == "NONE":
                return []
            items = []
            for line in response.strip().split('\n'):
                line = line.strip()
                if line.startswith('- '):
                    text = line[2:].strip()
                    if text and len(text) > 10:
                        items.append({
                            "finding":  text,
                            "paper_id": paper_id,
                            "citation": 1
                        })
            return items[:5]
        except Exception as e:
            print(f"⚠️ Findings extraction failed: {e}")
            return []

    def _identify_gaps(
        self, answer: str, context: str, paper_id: str
    ) -> List[Dict]:
        prompt = f"""Extract research limitations or gaps that are EXPLICITLY stated in this text.

TEXT:
{answer[:1500]}

RULES:
1. Only extract limitations the authors or text explicitly acknowledge
2. Phrases to look for: "cannot handle", "limited to", "does not scale",
   "future work", "not tested on", "struggles with", "designed only for",
   "quadratic complexity", "not suitable for"
3. Do NOT invent limitations not in the text
4. If none found: return exactly NONE

Format: one item per line starting with "- "
Maximum 3 items."""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.1, max_tokens=400
            )
            if not response or response.strip().upper() == "NONE":
                return []
            items = []
            for line in response.strip().split('\n'):
                line = line.strip()
                if line.startswith('- '):
                    text = line[2:].strip()
                    if text and len(text) > 10:
                        items.append({
                            "type":        "limitation",
                            "description": text,
                            "paper_id":    paper_id
                        })
            return items[:3]
        except Exception as e:
            print(f"⚠️ Gap extraction failed: {e}")
            return []

    def _suggest_followups(self, query_type: str, answer: str) -> List[str]:
        if not answer or len(answer) < 50:
            return []
        prompt = f"""Based on this research answer, generate 3 specific follow-up questions.

ANSWER: {answer[:600]}

Requirements:
- Use actual model/paper names from the answer
- Ask about aspects NOT already covered
- Be specific and concrete
- Do NOT ask generic questions like "tell me more"

Format: one per line starting with "- " """

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.3, max_tokens=200
            )
            suggestions = []
            for line in response.strip().split('\n'):
                line = line.strip()
                if line.startswith('- ') and len(line) > 22:
                    suggestions.append(line[2:].strip())
            return suggestions[:3]
        except Exception:
            return []