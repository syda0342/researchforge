"""
ProductionRAG: 4-Phase Research Pipeline
Phase 1: Multi-query construction
Phase 2: Hybrid retrieval (chunks → parents + RAPTOR)
Phase 3: Fusion + embedding rerank
Phase 4: Answer generation + Discovery
"""
import json
import uuid
import sys
import os
from pathlib import Path
from typing import List, Dict, Tuple, Optional

import chromadb
from langchain.schema import Document

# ── Path setup ────────────────────────────────────────────────────────
BASE_DIR = str(Path(__file__).resolve().parents[2])
ROOT_DIR = str(Path(__file__).resolve().parents[3])
for p in [BASE_DIR, ROOT_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

# ── Imports ───────────────────────────────────────────────────────────
try:
    from ..agents.orchestrator        import OrchestratorAgent
    from ..agents.discovery           import DiscoveryAgent
    from ..indexing.embedder          import Embedder
    from ..llm.answer_generator       import AnswerGenerator
    from ..retrieval.citation_tracker import CitationTracker
    from ..retrieval.crag             import CRAG
except ImportError:
    try:
        from services.agents.orchestrator        import OrchestratorAgent
        from services.agents.discovery           import DiscoveryAgent
        from services.indexing.embedder          import Embedder
        from services.llm.answer_generator       import AnswerGenerator
        from services.retrieval.citation_tracker import CitationTracker
        from services.retrieval.crag             import CRAG
    except ImportError:
        from agents.orchestrator        import OrchestratorAgent
        from agents.discovery           import DiscoveryAgent
        from indexing.embedder          import Embedder
        from llm.answer_generator       import AnswerGenerator
        from retrieval.citation_tracker import CitationTracker
        from retrieval.crag             import CRAG

# ── PostgreSQL ────────────────────────────────────────────────────────
try:
    from db.postgresql import engine
    from sqlalchemy import text as sql_text
except Exception:
    engine   = None
    sql_text = None


class ProductionRAG:

    def __init__(self, chroma_host: str = 'localhost', chroma_port: int = 8000):
        self.chroma       = chromadb.HttpClient(host=chroma_host, port=chroma_port)
        self.chunks_coll  = self.chroma.get_or_create_collection("chunks")
        self.parents_coll = self.chroma.get_or_create_collection("parents")
        self.raptor_coll  = self.chroma.get_or_create_collection("raptor")

        self.embedder     = Embedder()
        self.orchestrator = OrchestratorAgent()
        self.discovery    = DiscoveryAgent()
        self.answer_gen   = AnswerGenerator()
        self.crag         = CRAG()

        self.all_papers = self._load_papers_from_postgres()

    # ══════════════════════════════════════════════════════════════════
    # PUBLIC ENTRY POINT
    # ══════════════════════════════════════════════════════════════════

    def answer_question(self, question: str, session_id: str = None) -> Dict:
        print("\n" + "=" * 60)
        print(f"❓ QUESTION: {question}")
        print("=" * 60)

        session_context = self._load_session_context(session_id)

        # ── Orchestrator ──────────────────────────────────────────────
        orch = self.orchestrator.analyze(
            question,
            retrieved_docs  = None,
            all_papers      = self.all_papers,
            session_context = session_context
        )

        print(
            f"  🎯 Type: {orch.query_type} | "
            f"Scope: {orch.scope} | "
            f"Web: {orch.use_web}"
        )

        # ── Short-circuit: greeting / invalid ─────────────────────────
        if orch.query_type in ("greeting", "invalid"):
            msg = {
                "greeting": "Hello! Ask me anything about your uploaded papers.",
                "invalid":  "Please ask a clear research question."
            }.get(orch.query_type, "Please try again.")

            return {
                "orchestrator": {
                    "query_type":  orch.query_type,
                    "scope":       "general",
                    "paper_ids":   [],
                    "use_web":     False,
                    "is_followup": False,
                    "warnings":    orch.warnings,
                    "valid":       orch.valid
                },
                "rag": {
                    "answer":      msg,
                    "citations":   [],
                    "papers_used": [],
                    "num_sources": 0,
                    "source":      "local"
                },
                "discovery": {
                    "methodologies":     [],
                    "findings":          [],
                    "gaps":              [],
                    "suggested_queries": []
                }
            }

        # ── Phase 1 ───────────────────────────────────────────────────
        print("\n📋 PHASE 1: Query Construction...")
        variants = self._phase1_build_variants(question)
        print(f"  ✓ Generated {len(variants)} query variants")

        # ── Phase 2 ───────────────────────────────────────────────────
        print("\n🔍 PHASE 2: Hybrid Retrieval...")
        raw_docs = self._phase2_retrieve(question, variants)

        scoped_docs = self._apply_scope(raw_docs, orch.scope, orch.paper_ids, question)

        if orch.use_web:
            print("  🌐 CRAG: use_web=True — fetching web results...")
            web_docs = self.crag.fallback_retrieve(question)
            if web_docs:
                scoped_docs = web_docs + scoped_docs[:8]
        else:
            print("  ✅ CRAG: Skipping — orchestrator said use_web=False")

        # ── Phase 3 ───────────────────────────────────────────────────
        print("\n⚙️ PHASE 3: Fusion + Reranking...")

        # Survey queries need more docs to cover all papers
        top_k      = 20 if orch.scope == "survey" else 10
        final_docs = self._phase3_rerank(question, scoped_docs, top_k=top_k)

        # ── Phase 4 ───────────────────────────────────────────────────
        print("\n✍️ PHASE 4: Answer Generation...")

        # For survey: pass up to 15 docs so more papers are cited
        gen_docs = final_docs[:15] if orch.scope == "survey" else final_docs

        rag_answer  = self.answer_gen.generate(
            question,
            gen_docs,
            session_context=session_context,
            query_type=orch.query_type
        )
        answer_text = rag_answer.get("answer", "")

        # ── CRAG auto-trigger: ONLY for out-of-domain queries ─────────
        if (
            "not covered in your uploaded papers" in answer_text.lower()
            and orch.query_type == "general"
            and not orch.is_followup
        ):
            print("  🌐 CRAG auto-triggered (out-of-domain query)...")
            web_docs = self.crag.fallback_retrieve(question)
            if web_docs:
                rag_answer  = self.answer_gen.generate(question, web_docs)
                answer_text = rag_answer.get("answer", "")
                rag_answer["source"] = "web_fallback"

        # ── Discovery ─────────────────────────────────────────────────
        citations   = rag_answer.get("citations", [])
        papers_used = self._citations_to_papers_used(citations)
        rag_answer["papers_used"] = papers_used

        discovery_result = self.discovery.analyze(
            rag_result     = rag_answer,
            paper_registry = self.all_papers,
            query_type     = orch.query_type
        )

        # ── Log ───────────────────────────────────────────────────────
        print(f"\n{'='*60}")
        print(f"✅ ANSWER: {answer_text[:120]}...")
        print(f"📚 SCOPE: {orch.scope} | PAPERS: {orch.paper_ids[:5]}")
        print(f"🔬 METHODOLOGIES: {len(discovery_result.get('methodologies', []))}")
        print(f"📊 FINDINGS:      {len(discovery_result.get('findings', []))}")
        print(f"🎯 GAPS:          {len(discovery_result.get('gaps', []))}")
        print("=" * 60)

        # ── Save session ──────────────────────────────────────────────
        self._save_turn_to_redis(session_id, question, citations)

        return {
            "orchestrator": {
                "query_type":  orch.query_type,
                "scope":       orch.scope,
                "paper_ids":   orch.paper_ids,
                "use_web":     orch.use_web,
                "is_followup": orch.is_followup,
                "warnings":    orch.warnings,
                "valid":       orch.valid
            },
            "rag": {
                "answer":      answer_text,
                "citations":   citations,
                "papers_used": papers_used,
                "num_sources": rag_answer.get("num_sources", 0),
                "source":      rag_answer.get("source", "local")
            },
            "discovery": discovery_result
        }

    # ══════════════════════════════════════════════════════════════════
    # PHASE 1 — Query Variants
    # ══════════════════════════════════════════════════════════════════

    def _phase1_build_variants(self, question: str) -> List[str]:
        try:
            from ..llm.client import chat
        except ImportError:
            try:
                from services.llm.client import chat
            except ImportError:
                from llm.client import chat

        prompt = f"""Generate 4 alternative search queries for this research question.
Use different vocabulary — synonyms, technical terms, paper-specific language.
One query per line. No bullets. No numbers.

QUESTION: {question}"""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.3, max_tokens=200
            )
            extras = [
                q.strip() for q in response.strip().split('\n')
                if q.strip() and len(q.strip()) > 10
            ]
            return [question] + extras[:4]
        except Exception:
            return [question]

    # ══════════════════════════════════════════════════════════════════
    # PHASE 2 — Hybrid Retrieval
    # ══════════════════════════════════════════════════════════════════

    def _phase2_retrieve(self, question: str, variants: List[str]) -> List[Document]:
        try:
            embeddings = self.embedder.embed(variants)
        except Exception as e:
            print(f"  ⚠️ Embedding failed: {e}")
            return []

        parent_id_set: set = set()
        total_chunks = 0

        for emb in embeddings[:3]:
            try:
                res = self.chunks_coll.query(
                    query_embeddings=[emb],
                    n_results=10,
                    include=["metadatas"]
                )
                for meta in res["metadatas"][0]:
                    total_chunks += 1
                    paper_id  = meta.get("paper_id", "")
                    parent_id = meta.get("parent_id", "")
                    if paper_id and parent_id:
                        parent_id_set.add(f"{paper_id}_{parent_id}")
            except Exception as e:
                print(f"  ⚠️ Chunk query failed: {e}")

        print(f"  🔍 Reconstructed {len(parent_id_set)} parent IDs from {total_chunks} chunks")

        parent_docs: List[Document] = []
        id_list = list(parent_id_set)[:15]

        if id_list:
            try:
                res = self.parents_coll.get(
                    ids=id_list,
                    include=["documents", "metadatas"]
                )
                for doc_text, meta in zip(res["documents"], res["metadatas"]):
                    parent_docs.append(Document(
                        page_content=doc_text,
                        metadata={**meta, "doc_type": "parent_chunk"}
                    ))
                print(f"  📦 ChromaDB returned {len(parent_docs)} parents")
            except Exception:
                # Fallback: semantic query
                try:
                    res = self.parents_coll.query(
                        query_embeddings=[embeddings[0]],
                        n_results=10,
                        include=["documents", "metadatas"]
                    )
                    for doc_text, meta in zip(res["documents"][0], res["metadatas"][0]):
                        parent_docs.append(Document(
                            page_content=doc_text,
                            metadata={**meta, "doc_type": "parent_chunk"}
                        ))
                    print(f"  📦 ChromaDB returned {len(parent_docs)} parents (fallback)")
                except Exception as e2:
                    print(f"  ⚠️ Parent retrieval failed: {e2}")

        print(f"  ✅ Retrieved {len(parent_docs)} parent documents")
        print(f"  ✓ {total_chunks} chunks → {len(parent_docs)} parents")

        # ── RAPTOR — fetch 6 so scope filter has enough to work with ──
        raptor_docs: List[Document] = []
        try:
            res = self.raptor_coll.query(
                query_embeddings=[embeddings[0]],
                n_results=6,
                include=["documents", "metadatas"]
            )
            for doc_text, meta in zip(res["documents"][0], res["metadatas"][0]):
                raptor_docs.append(Document(
                    page_content=doc_text,
                    metadata={**meta, "doc_type": "raptor_summary"}
                ))
            print(f"  🌲 RAPTOR retrieved {len(raptor_docs)} summaries")
        except Exception as e:
            print(f"  ⚠️ RAPTOR failed: {e}")

        return parent_docs + raptor_docs

    # ══════════════════════════════════════════════════════════════════
    # SCOPE FILTER
    # ══════════════════════════════════════════════════════════════════

    def _apply_scope(
        self,
        docs: List[Document],
        scope: str,
        paper_ids: List[str],
        question: str
    ) -> List[Document]:

        if scope == "general" or not paper_ids:
            return docs

        if scope in ["per_paper", "set"]:
            # Filter parent/child chunks by paper_id
            parent_filtered = [
                d for d in docs
                if d.metadata.get("paper_id") in paper_ids
                and d.metadata.get("doc_type") != "raptor_summary"
            ]
            # Filter RAPTOR summaries separately — must match target paper
            raptor_filtered = [
                d for d in docs
                if d.metadata.get("doc_type") == "raptor_summary"
                and d.metadata.get("paper_id") in paper_ids
            ]

            filtered = parent_filtered + raptor_filtered

            if len(parent_filtered) < 3:
                print(
                    f"  🎯 Scope filter left {len(parent_filtered)} docs — "
                    f"fetching directly for {paper_ids}"
                )
                fetched  = self._fetch_for_papers(question, paper_ids, n_per_paper=5)
                filtered = fetched + raptor_filtered

            return filtered

        if scope == "survey":
            # Ensure every known paper gets at least one doc
            return self._enforce_diversity(docs, paper_ids, question)

        return docs

    def _fetch_for_papers(
        self, question: str, paper_ids: List[str], n_per_paper: int = 5
    ) -> List[Document]:
        docs: List[Document] = []
        try:
            emb = self.embedder.embed([question])[0]
        except Exception:
            return []

        for pid in paper_ids:
            try:
                res = self.parents_coll.query(
                    query_embeddings=[emb],
                    where={"paper_id": {"$eq": pid}},
                    n_results=n_per_paper,
                    include=["documents", "metadatas"]
                )
                for doc_text, meta in zip(res["documents"][0], res["metadatas"][0]):
                    docs.append(Document(
                        page_content=doc_text,
                        metadata={**meta, "doc_type": "parent_chunk"}
                    ))
            except Exception as e:
                print(f"  ⚠️ Direct fetch failed for {pid}: {e}")

        return docs

    def _enforce_diversity(
        self, docs: List[Document], paper_ids: List[str], question: str
    ) -> List[Document]:
        """For survey: guarantee every paper gets at least 1 doc."""
        covered = {d.metadata.get("paper_id") for d in docs}
        missing = [pid for pid in paper_ids if pid not in covered]

        if missing:
            print(f"  📚 Survey diversity: filling {len(missing)} missing papers")
            # Fetch 2 per missing paper so the LLM has something to work with
            extra = self._fetch_for_papers(question, missing, n_per_paper=2)
            docs  = docs + extra

        covered_after = {d.metadata.get("paper_id") for d in docs}
        print(f"  📚 Survey coverage: {len(covered_after)}/{len(paper_ids)} papers")

        return docs

    # ══════════════════════════════════════════════════════════════════
    # PHASE 3 — Rerank
    # ══════════════════════════════════════════════════════════════════

    def _phase3_rerank(
        self, question: str, docs: List[Document], top_k: int = 10
    ) -> List[Document]:
        if not docs:
            return []

        # Deduplicate by content fingerprint
        seen:   set            = set()
        unique: List[Document] = []
        for doc in docs:
            fp = hash(doc.page_content[:120])
            if fp not in seen:
                seen.add(fp)
                unique.append(doc)

        print(f"  ✓ Reranked to top {min(top_k, len(unique))} docs")

        if len(unique) <= top_k:
            print(f"  ✓ Compressed to {len(unique)} final docs")
            return unique

        try:
            import numpy as np
            q_emb  = self.embedder.embed([question])[0]
            d_embs = self.embedder.embed([d.page_content for d in unique])
            q_vec  = np.array(q_emb)

            scored = []
            for doc, d_emb in zip(unique, d_embs):
                d_vec = np.array(d_emb)
                norm  = np.linalg.norm(q_vec) * np.linalg.norm(d_vec)
                score = float(np.dot(q_vec, d_vec) / (norm + 1e-9))
                doc.metadata["relevance_score"] = round(score, 4)
                scored.append((score, doc))

            scored.sort(key=lambda x: x[0], reverse=True)
            final = [doc for _, doc in scored[:top_k]]
            print(f"  ✓ Compressed to {len(final)} final docs")
            return final

        except Exception as e:
            print(f"  ⚠️ Reranking failed ({e}), using top {top_k}")
            print(f"  ✓ Compressed to {min(top_k, len(unique))} final docs")
            return unique[:top_k]

    # ══════════════════════════════════════════════════════════════════
    # HELPERS
    # ══════════════════════════════════════════════════════════════════

    def _load_papers_from_postgres(self) -> List[Dict]:
        if not engine or not sql_text:
            print("⚠️ PostgreSQL not available — paper registry empty")
            return []
        try:
            with engine.connect() as conn:
                rows = conn.execute(sql_text(
                    "SELECT id, filename, title, authors, year, domain, key_concepts "
                    "FROM papers ORDER BY id"
                )).fetchall()

            papers = []
            for row in rows:
                pid = Path(row[1]).stem if row[1] else str(row[0])

                # Parse key_concepts JSON if stored as string
                kc = row[6] if len(row) > 6 else None
                if isinstance(kc, str):
                    try:
                        kc = json.loads(kc)
                    except Exception:
                        kc = []

                papers.append({
                    "paper_id":     pid,
                    "db_id":        row[0],
                    "filename":     row[1] or "",
                    "title":        row[2] or pid,
                    "authors":      row[3] or "",
                    "year":         row[4],
                    "domain":       row[5] if len(row) > 5 else "",
                    "key_concepts": kc or []
                })

            print(f"✅ Orchestrator: Loaded {len(papers)} papers from PostgreSQL")
            return papers

        except Exception as e:
            print(f"⚠️ Could not load papers from PostgreSQL: {e}")
            return []

    def _load_session_context(self, session_id: str) -> Dict:
        if not session_id:
            return {}
        try:
            import redis
            r   = redis.Redis(host='localhost', port=6379, decode_responses=True)
            raw = r.lrange(f"session:{session_id}:turns", -5, -1)
            return {"turns": [json.loads(t) for t in raw]}
        except Exception:
            return {}

    def _save_turn_to_redis(
        self,
        session_id: str,
        question:   str,
        citations:  List[Dict]
    ) -> None:
        if not session_id:
            return
        try:
            import redis
            r     = redis.Redis(host='localhost', port=6379, decode_responses=True)
            seen: set         = set()
            pused: List[Dict] = []
            for c in citations:
                pid = c.get("source") or c.get("paper_id") or ""
                if pid and pid not in seen:
                    seen.add(pid)
                    pused.append({"paper_id": pid, "source": pid})

            turn = {"query": question, "papers_used": pused}
            r.rpush(f"session:{session_id}:turns", json.dumps(turn))
            r.expire(f"session:{session_id}:turns", 3600)
        except Exception as e:
            print(f"⚠️ Redis turn save failed: {e}")

    def _citations_to_papers_used(self, citations: List[Dict]) -> List[Dict]:
        """
        Deduplicated list of papers cited — full metadata for every
        doc type: parent, raptor, web, child.
        """
        seen:   set        = set()
        result: List[Dict] = []

        for i, cit in enumerate(citations, start=1):
            pid = cit.get("source") or cit.get("paper_id") or "unknown"
            if pid not in seen:
                seen.add(pid)

                # Full preview — longer for raptor/parent
                dt           = cit.get("doc_type", "chunk")
                preview_raw  = cit.get("text_preview") or ""
                preview_len  = 400 if dt in ("raptor_summary", "parent_chunk") else 200
                preview      = preview_raw[:preview_len] + ("…" if len(preview_raw) > preview_len else "")

                result.append({
                    "id":              i,
                    "source":          pid,
                    "paper_name":      cit.get("paper_name", f"{pid}.pdf"),
                    "title":           cit.get("title", pid),
                    "authors":         cit.get("authors", ""),
                    "year":            cit.get("year"),
                    "page":            cit.get("page"),
                    "section":         cit.get("section"),
                    "text_preview":    preview,
                    "relevance_score": cit.get("relevance_score", 0.0),
                    "doc_type":        dt,
                    "dedup_key":       cit.get("dedup_key", "")
                })

        return result