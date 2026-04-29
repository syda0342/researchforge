"""
Orchestrator Agent: Classification + Scope Detection + Follow-up Memory
"""
import uuid
import re
from typing import List, Dict, Tuple
from dataclasses import dataclass, field
from langsmith import traceable


@dataclass
class OrchestratorResult:
    query_type: str
    valid: bool
    needs_discovery: bool
    warnings: List[str]
    paper_registry: List[Dict]
    retrieval_strategy: str
    scope: str = "survey"
    paper_ids: List[str] = field(default_factory=list)
    use_web: bool = False
    is_followup: bool = False


class OrchestratorAgent:

    def __init__(self):
        self.run_id = str(uuid.uuid4())

    @traceable(
        name="Orchestrator Analysis",
        run_type="chain",
        tags=["agent", "orchestrator"],
        metadata={"agent": "orchestrator"}
    )
    def analyze(
        self,
        query: str,
        retrieved_docs=None,
        all_papers: List[Dict] = None,
        session_context: Dict = None
    ) -> OrchestratorResult:

        query_lower = query.lower().strip()

        # Guard 1 — greeting BEFORE length check
        if query_lower in {"hello", "hi", "hey", "thanks", "thank you",
                           "okay", "ok", "sure", "great"}:
            return OrchestratorResult(
                query_type="greeting", valid=True, needs_discovery=False,
                warnings=[], paper_registry=[], retrieval_strategy="none",
                scope="general", use_web=False
            )

        # Guard 2 — too short
        words = query.strip().split()
        if len(words) < 3:
            return OrchestratorResult(
                query_type="invalid", valid=False, needs_discovery=False,
                warnings=["Query too short. Please ask a full research question."],
                paper_registry=[], retrieval_strategy="none"
            )

        # Guard 3 — nonsense
        meaningful  = [w for w in words if re.match(r'^[a-zA-Z]{3,}$', w.lower())]
        alpha_ratio = sum(c.isalpha() for c in query) / max(len(query), 1)
        if len(meaningful) < 2 or alpha_ratio < 0.6:
            return OrchestratorResult(
                query_type="invalid", valid=False, needs_discovery=False,
                warnings=["Please ask a clear research question."],
                paper_registry=[], retrieval_strategy="none"
            )

        # Classify
        query_type = self._classify_query_with_llm(query)

        if query_type == "invalid":
            return OrchestratorResult(
                query_type="invalid", valid=False, needs_discovery=False,
                warnings=["Please ask a clear research question."],
                paper_registry=[], retrieval_strategy="none"
            )

        # Scope + followup
        scope, paper_ids, is_followup = self._detect_scope(
            query, all_papers or [], session_context or {}
        )

        use_web         = (query_type == "general")
        needs_discovery = query_type in ["comparison", "gap_analysis", "methodology", "findings"]
        paper_registry  = self._build_paper_registry(retrieved_docs) if retrieved_docs else []
        warnings        = self._generate_warnings(query_type, paper_registry)

        print(f"  🎯 Type: {query_type} | Scope: {scope} | Web: {use_web}")

        return OrchestratorResult(
            query_type=query_type,
            valid=True,
            needs_discovery=needs_discovery,
            warnings=warnings,
            paper_registry=paper_registry,
            retrieval_strategy=self._get_strategy(query_type),
            scope=scope,
            paper_ids=paper_ids,
            use_web=use_web,
            is_followup=is_followup
        )

    def _detect_scope(
        self,
        query: str,
        all_papers: List[Dict],
        session_context: Dict
    ) -> Tuple[str, List[str], bool]:

        q            = query.lower().strip()
        recent_turns = session_context.get("turns", [])

        # ── Follow-up: pronoun-only detection (NO is_short) ───────────
        # is_short was removed — it caused "What methodology does DistilBERT use?"
        # (6 words) to incorrectly fire as a follow-up
        FOLLOWUP_SIGNALS = [
            ' it ', ' its ', ' they ', ' them ', ' these ', ' this ',
            ' that ', ' the model', ' the paper', ' the approach',
            ' the method', ' the author'
        ]
        has_pronoun = any(w in f' {q} ' for w in FOLLOWUP_SIGNALS)

        # Only treat as follow-up if pronoun found AND no specific paper is named
        names_paper = any(
            re.search(r'\b' + re.escape((p.get("paper_id") or "").lower()) + r'\b', q)
            for p in all_papers
            if len(p.get("paper_id") or "") >= 3
        )

        if has_pronoun and not names_paper and recent_turns:
            for turn in reversed(recent_turns):
                raw = turn.get("papers_used", [])
                if not isinstance(raw, list) or not raw:
                    continue
                cleaned = []
                for p in raw:
                    if isinstance(p, dict):
                        pid = p.get("paper_id") or p.get("source") or p.get("id")
                        if pid:
                            cleaned.append(str(pid))
                    elif isinstance(p, str) and p:
                        cleaned.append(p)
                if cleaned:
                    print(f"  🔁 Follow-up → using last papers: {cleaned[:1]}")
                    return "per_paper", cleaned[:1], True

        # ── Whole-word paper name matching ────────────────────────────
        matched = []
        for paper in all_papers:
            pid         = (paper.get("paper_id") or "").lower()
            title_words = (paper.get("title") or "").lower()

            if pid and len(pid) >= 3:
                if re.search(r'\b' + re.escape(pid) + r'\b', q):
                    if paper["paper_id"] not in matched:
                        matched.append(paper["paper_id"])
                    continue

            title_tokens = [w for w in title_words.split() if len(w) > 4]
            title_hits   = sum(
                1 for t in title_tokens
                if re.search(r'\b' + re.escape(t) + r'\b', q)
            )
            if title_tokens and title_hits >= 2:
                if paper["paper_id"] not in matched:
                    matched.append(paper["paper_id"])

        if   len(matched) == 0: return "survey",    [p["paper_id"] for p in all_papers], False
        elif len(matched) == 1: return "per_paper",  matched,                             False
        else:                   return "set",         matched,                             False

    def _classify_query_with_llm(self, query: str) -> str:
        try:
            from ..llm.client import chat
        except ImportError:
            return self._classify_query_with_regex(query)

        prompt = f"""Classify this research query into ONE category.

QUERY: "{query}"

RULES — apply strictly in this order:
1. Contains "compare", "vs", "versus", "difference between", "contrast", OR explicitly names 2+ models/papers → comparison
2. Asks HOW something works, training steps, architecture, implementation, procedure → methodology
3. Asks about results, accuracy, benchmarks, scores, metrics, performance → findings
4. Asks about limitations, drawbacks, gaps, future work, cannot, struggles → gap_analysis
5. Topic is completely outside AI/ML/NLP/CV (quantum computing, biology, finance, sports, cooking, weather) → general
6. Everything else → simple

CRITICAL RULES:
- "Compare the methodology of X and Y" → comparison  (compare always wins)
- Any query about a paper or model NOT in AI/ML/NLP/CV → general

EXAMPLES:
"Compare BERT and RoBERTa training" → comparison
"What methodology does BERT use?" → methodology
"What results did RoBERTa achieve?" → findings
"What are Longformer's limitations?" → gap_analysis
"What is the latest research on quantum computing?" → general
"What is the Transformer architecture?" → simple
"What is photosynthesis?" → general
"xyz abc def" → invalid

Answer with ONLY ONE WORD: comparison / methodology / findings / gap_analysis / general / simple / invalid"""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.0, max_tokens=10
            ).strip().lower()
            valid = ["comparison", "methodology", "findings",
                     "gap_analysis", "general", "simple", "invalid"]
            if response in valid:
                return response
            print(f"⚠️ LLM returned '{response}', using regex")
            return self._classify_query_with_regex(query)
        except Exception as e:
            print(f"⚠️ LLM classification failed: {e}")
            return self._classify_query_with_regex(query)

    def _classify_query_with_regex(self, query: str) -> str:
        q = query.lower()
        if re.search(r"(compare|vs\.?|versus|difference|differ|contrast)", q):
            return "comparison"
        if re.search(r"(better|worse|superior|inferior).*?(than|to|over)", q):
            return "comparison"
        if re.search(r"(how|what).*(work|train|implement|build|design|architecture)", q):
            return "methodology"
        if re.search(r"(method|approach|technique|strategy|algorithm|process|procedure)", q):
            return "methodology"
        if re.search(r"(pre[- ]?train|fine[- ]?tun|optimi[zs])", q):
            return "methodology"
        if re.search(r"(result|finding|outcome|performance|accuracy|score|metric)", q):
            return "findings"
        if re.search(r"(benchmark|SOTA|state[- ]?of[- ]?the[- ]?art)", q):
            return "findings"
        if re.search(r"(limitation|drawback|weakness|gap|future work)", q):
            return "gap_analysis"
        if re.search(r"(cannot|can't|unable|fail|struggle)", q):
            return "gap_analysis"
        if re.search(r"(quantum|biology|chemistry|climate|finance|sports|cooking|weather|history|politics)", q):
            return "general"
        return "simple"

    def _build_paper_registry(self, docs) -> List[Dict]:
        if not docs:
            return []
        papers = {}
        for doc in docs:
            pid = doc.metadata.get('paper_id', '')
            if not pid:
                pname = doc.metadata.get('paper_name', '')
                if pname.endswith('.pdf'):
                    pid = pname.replace('.pdf', '')
            if pid and pid not in papers:
                title   = doc.metadata.get('title', pid)
                year    = doc.metadata.get('year', None)
                authors = doc.metadata.get('authors', '')
                if not title or title.strip() == '' or title == pid:
                    title = pid.replace('_', ' ').replace('-', ' ').title()
                if year == 0:
                    year = None
                papers[pid] = {
                    "paper_id": pid, "title": title,
                    "year": year, "authors": authors, "retrieved": True
                }
        return list(papers.values())

    def _generate_warnings(self, query_type: str, paper_registry: List[Dict]) -> List[str]:
        warnings = []
        if query_type == "gap_analysis" and len(paper_registry) < 2:
            warnings.append("⚠️ Gap analysis works best with 2+ papers")
        if query_type == "comparison" and len(paper_registry) < 2:
            warnings.append("⚠️ Comparison requires at least 2 papers")
        return warnings

    def _get_strategy(self, query_type: str) -> str:
        return {
            "comparison":   "multi_paper",
            "gap_analysis": "all_papers",
            "methodology":  "methodology_focus",
            "findings":     "findings_focus",
            "general":      "web_search"
        }.get(query_type, "best_match")