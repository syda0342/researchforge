"""
PHASE 0: INDEXING PIPELINE (Lance Martin Notebooks 1-4, 12, 13)
Integrates multimodal extraction with ResearchForge modules
"""
import sys
import os
import re
import json
import time
from pathlib import Path
import chromadb
from typing import Dict, List
import base64
from PIL import Image as PILImage
import io
from dotenv import load_dotenv
load_dotenv()

SKIP_VISION = True

try:
    from ..ingestion.pdf_parser import PDFParser
    from ..ingestion.metadata_extractor import MetadataExtractor
    from ..ingestion.figure_extractor import extract_images
    from ..ingestion.table_extractor import extract_tables
    from .semantic_chunker import SemanticChunker
    from .parent_child import create_parent_child_chunks
    from .raptor import build_raptor_tree
    from .embedder import Embedder
    from .chromadb_uploader import ChromaUploader
except ImportError:
    _src = str(Path(__file__).resolve().parents[2])
    if _src not in sys.path:
        sys.path.insert(0, _src)
    from ingestion.pdf_parser import PDFParser
    from ingestion.metadata_extractor import MetadataExtractor
    from ingestion.figure_extractor import extract_images
    from ingestion.table_extractor import extract_tables
    from indexing.semantic_chunker import SemanticChunker
    from indexing.parent_child import create_parent_child_chunks
    from indexing.raptor import build_raptor_tree
    from indexing.embedder import Embedder
    from indexing.chromadb_uploader import ChromaUploader


def get_groq_vision_client():
    try:
        from groq import Groq
        groq_vision_key = os.getenv("GROQ_VISION_KEY")
        if not groq_vision_key:
            print("⚠️  GROQ_VISION_KEY not found in .env")
            return None
        return Groq(api_key=groq_vision_key)
    except Exception as e:
        print(f"⚠️  Groq Vision init failed: {e}")
        return None


groq_vision_client = get_groq_vision_client()


def analyze_image_groq(image_bytes: bytes, prompt: str) -> str:
    if not groq_vision_client:
        raise Exception("Groq Vision client not initialized")
    try:
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        response = groq_vision_client.chat.completions.create(
            model="llama-3.2-11b-vision-preview",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/jpeg;base64,{image_base64}"
                    }}
                ]
            }],
            temperature=0.2,
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "rate_limit" in error_msg.lower():
            raise Exception(f"Groq Vision rate limit: {error_msg}")
        raise Exception(f"Groq Vision error: {error_msg}")


def _estimate_page(chunk_index: int, total_chunks: int, total_pages: int) -> int:
    """Estimate page number from chunk position when metadata unavailable."""
    if total_chunks == 0 or total_pages == 0:
        return 1
    ratio = chunk_index / max(total_chunks - 1, 1)
    return max(1, round(1 + ratio * (total_pages - 1)))


def _get_chunk_page(chunk, chunk_index: int, total_chunks: int, total_pages: int) -> int:
    """Get page number from chunk metadata, fall back to estimation."""
    # Try direct metadata access
    meta = getattr(chunk, 'metadata', {}) or {}
    page = meta.get('page') or meta.get('page_number') or meta.get('start_page')
    if page and int(page) > 0:
        return int(page)
    # Fall back to position-based estimate
    return _estimate_page(chunk_index, total_chunks, total_pages)


class IndexPipeline:
    def __init__(self, chroma_host='localhost', chroma_port=8000):
        self.chroma = chromadb.HttpClient(host=chroma_host, port=chroma_port)
        self.embedder = Embedder()
        self.uploader = ChromaUploader(self.chroma)

        self.chunks_coll  = self.chroma.get_or_create_collection("chunks")
        self.parents_coll = self.chroma.get_or_create_collection("parents")
        self.raptor_coll  = self.chroma.get_or_create_collection("raptor")
        self.images_coll  = self.chroma.get_or_create_collection("images")
        self.tables_coll  = self.chroma.get_or_create_collection("tables")

    def _is_already_indexed(self, paper_id: str) -> bool:
        try:
            results = self.chunks_coll.get(
                where={"paper_id": {"$eq": paper_id}},
                limit=1
            )
            return len(results.get("ids", [])) > 0
        except Exception:
            return False

    def get_paper_metadata(self, paper_id: str) -> dict:
        try:
            results = self.chunks_coll.get(
                where={"paper_id": {"$eq": paper_id}},
                limit=1,
                include=["metadatas"]
            )
            if results["metadatas"]:
                m = results["metadatas"][0]
                return {
                    "title":    m.get("title", "Unknown"),
                    "authors":  m.get("authors", "").split(", "),
                    "year":     m.get("year", None),
                    "venue":    m.get("venue", ""),
                    "keywords": m.get("keywords", "").split(", "),
                    "abstract": None,
                }
        except Exception:
            pass
        return {"title": paper_id, "authors": [], "year": None,
                "venue": "", "keywords": [], "abstract": None}

    def _detect_paper_context(self, paper_id: str, raptor_nodes: list) -> dict:
        top_nodes = [n for n in raptor_nodes if n.get('level', 0) >= 2]
        if not top_nodes:
            top_nodes = raptor_nodes[-3:] if len(raptor_nodes) >= 3 else raptor_nodes

        text = "\n\n".join(n['summary'] for n in top_nodes[:3])

        try:
            try:
                from services.llm.client import chat
            except ImportError:
                from ..llm.client import chat

            prompt = f"""Analyze this research paper summary. Return ONLY a single JSON object, no extra text.

{{"domain":"field in 1-3 words","key_concepts":["term1","term2","term3","term4","term5"],"research_type":"empirical OR theoretical OR survey","main_contribution":"one sentence"}}

Text: {text[:2000]}"""

            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=250
            )

            clean = re.sub(r'```json|```', '', response).strip()
            json_match = re.search(r'\{[^{}]*\}', clean, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    "domain":            str(result.get("domain", "unknown"))[:100],
                    "key_concepts":      list(result.get("key_concepts", []))[:10],
                    "research_type":     str(result.get("research_type", "unknown"))[:50],
                    "main_contribution": str(result.get("main_contribution", ""))[:500]
                }

        except Exception as e:
            print(f"  ⚠️ Context detection failed for {paper_id}: {e}")

        return {"domain": "unknown", "key_concepts": [],
                "research_type": "unknown", "main_contribution": ""}

    def _save_context_to_postgres(self, paper_id: str, context: dict):
        try:
            from db.postgresql import engine
            from sqlalchemy import text

            with engine.connect() as conn:
                result = conn.execute(text(
                    "UPDATE papers SET domain=:domain, key_concepts=:kc, "
                    "research_type=:rt, main_contribution=:mc "
                    "WHERE paper_id=:pid OR filename=:fname"
                ), {
                    "domain": context["domain"],
                    "kc":     json.dumps(context["key_concepts"]),
                    "rt":     context["research_type"],
                    "mc":     context["main_contribution"],
                    "pid":    paper_id,
                    "fname":  f"{paper_id}.pdf"
                })
                conn.commit()

                if result.rowcount == 0:
                    print(f"  ⚠️ No row found for {paper_id} — skipping")
                else:
                    print(f"  ✅ Saved: {context['domain']} | {context['main_contribution'][:60]}")

        except Exception as e:
            print(f"  ⚠️ Context save failed for {paper_id}: {e}")

    def index_paper(self, pdf_path: Path) -> Dict:
        pdf_path = Path(pdf_path)
        paper_id = pdf_path.stem
        print(f"\n{'='*60}\n📄 {pdf_path.name}\n{'='*60}")

        if self._is_already_indexed(paper_id):
            print(f"⏭️  Skipping '{paper_id}' — already indexed in ChromaDB")
            existing_db_id = None
            try:
                from db.postgresql import engine
                from sqlalchemy import text
                if engine:
                    with engine.connect() as conn:
                        row = conn.execute(text(
                            "SELECT id FROM papers WHERE filename = :filename LIMIT 1"
                        ), {"filename": pdf_path.name}).fetchone()
                        if row:
                            existing_db_id = row[0]
                            print(f"   ✅ Found existing DB ID: {existing_db_id}")
            except Exception as e:
                print(f"   ⚠️ Failed to get existing ID: {e}")

            meta = self.get_paper_metadata(paper_id)
            return {
                "paper_id": existing_db_id or 0,
                "filename": pdf_path.name,
                "chunks": 0, "parents": 0, "raptor": 0,
                "images": 0, "tables": 0, "metadata": meta,
            }

        # ── 1. PDF PARSING ────────────────────────────────────────────
        parser = PDFParser()
        parsed = parser.parse(str(pdf_path))
        total_pages = parsed.get('num_pages', 1)
        print(f"✅ Parsed {total_pages} pages")

        # ── 2. METADATA EXTRACTION ────────────────────────────────────
        extractor = MetadataExtractor()
        metadata = extractor.extract(parsed['text'], pdf_path.name)
        print(f"✅ Metadata: {metadata.get('title', 'N/A')}")

        # ── 3. SEMANTIC CHUNKING ──────────────────────────────────────
        chunker = SemanticChunker(chunk_size=512, overlap=50)
        chunks = chunker.chunk(parsed['text'])
        total_chunks = len(chunks)

        # ── GUARD: reject PDFs with no extractable text ──────────────
        if total_chunks == 0:
            raise ValueError(
                f"No text could be extracted from '{pdf_path.name}'. "
                f"The file may be a scanned image, password-protected, or corrupt. "
                f"Please upload a text-based PDF."
            )

        print(f"✅ {total_chunks} semantic chunks")

        # ── 4. PARENT-CHILD ───────────────────────────────────────────
        parent_chunks = create_parent_child_chunks(chunks, parent_size=1500)
        total_parents = len(parent_chunks)
        print(f"✅ {total_parents} parent chunks")

        # ── 5. EMBED ──────────────────────────────────────────────────
        chunk_embeddings  = self.embedder.embed([c.page_content for c in chunks])
        parent_embeddings = self.embedder.embed([p.page_content for p in parent_chunks])

        # ── 6. CLEAN METADATA ─────────────────────────────────────────
        clean_metadata = {
            "title":    str(metadata.get('title')   or 'Unknown'),
            "authors":  ", ".join(metadata.get('authors') or []) or 'Unknown',
            "year":     int(metadata.get('year')    or 0),
            "venue":    str(metadata.get('venue')   or ''),
            "keywords": ", ".join(metadata.get('keywords') or []) or '',
        }

        # ── 7. UPLOAD CHUNKS ──────────────────────────────────────────
        # Page number: read from chunk metadata if available, else estimate
        # from position. This gives researchers approximate location
        # (e.g. "p.4") even without exact PDF coordinate tracking.
        self.chunks_coll.add(
            documents=[c.page_content for c in chunks],
            embeddings=chunk_embeddings,
            metadatas=[{
                "paper_id":   paper_id,
                "paper_name": pdf_path.name,
                "parent_id":  f"parent_{i // 3}",
                "page":       _get_chunk_page(c, i, total_chunks, total_pages),
                **clean_metadata
            } for i, c in enumerate(chunks)],
            ids=[f"{paper_id}_chunk_{i}" for i in range(total_chunks)]
        )
        print(f"✅ {total_chunks} chunks uploaded with page numbers")

        # ── 8. UPLOAD PARENTS ─────────────────────────────────────────
        # Parent page = page of its first child chunk (every 3 chunks = 1 parent)
        self.parents_coll.add(
            documents=[p.page_content for p in parent_chunks],
            embeddings=parent_embeddings,
            metadatas=[{
                "paper_id":   paper_id,
                "paper_name": pdf_path.name,
                "type":       "parent",
                "page":       _get_chunk_page(
                                  parent_chunks[j],
                                  j * 3,          # first child index
                                  total_chunks,
                                  total_pages
                              ),
                **clean_metadata
            } for j in range(total_parents)],
            ids=[f"{paper_id}_parent_{i}" for i in range(total_parents)]
        )
        print(f"✅ {total_parents} parents uploaded with page numbers")

        # ── 9. RAPTOR TREE ────────────────────────────────────────────
        raptor_nodes = build_raptor_tree(chunks, self.embedder, levels=3)
        raptor_embeddings = self.embedder.embed([n['summary'] for n in raptor_nodes])
        self.raptor_coll.add(
            documents=[n['summary'] for n in raptor_nodes],
            embeddings=raptor_embeddings,
            metadatas=[{
                "paper_id":   paper_id,
                "level":      n['level'],
                "cluster_id": n.get('cluster_id', 0)
            } for n in raptor_nodes],
            ids=[f"{paper_id}_raptor_{i}" for i in range(len(raptor_nodes))]
        )
        print(f"✅ {len(raptor_nodes)} RAPTOR nodes")

        # ── DETECT + SAVE PAPER CONTEXT ───────────────────────────────
        print("🧠 Detecting paper context...")
        context = self._detect_paper_context(paper_id, raptor_nodes)
        self._save_context_to_postgres(paper_id, context)

        # ── 10. IMAGES ────────────────────────────────────────────────
        images = extract_images(str(pdf_path), max_images=5)

        if images and not SKIP_VISION and groq_vision_client:
            print(f"   🖼️  Extracting {len(images)} images with Groq Vision...")
            time.sleep(5)
            image_summaries = []
            for img in images:
                try:
                    prompt = (
                        "Describe this research paper figure in 1-2 technical sentences. "
                        "Focus on what it shows: graph, architecture, results, or data. "
                        "Be specific and technical. Max 80 words."
                    )
                    summary = analyze_image_groq(img['bytes'], prompt)
                    if len(summary) < 20:
                        summary = f"Figure from {pdf_path.name}, page {img.get('page', '?')}"
                    else:
                        print(f"      ✅ {summary[:50]}...")
                    image_summaries.append(summary)
                    time.sleep(2.5)
                except Exception as e:
                    err = str(e)
                    if "429" in err or "rate_limit" in err.lower():
                        print("      ⚠️  Rate limit — waiting 15s...")
                        time.sleep(15)
                        try:
                            summary = analyze_image_groq(img['bytes'], prompt)
                            image_summaries.append(summary)
                            time.sleep(2.5)
                            continue
                        except Exception:
                            pass
                    image_summaries.append(
                        f"Figure from {pdf_path.name}, page {img.get('page', '?')}"
                    )
            img_embeddings = self.embedder.embed(image_summaries)
            self.images_coll.add(
                documents=image_summaries,
                embeddings=img_embeddings,
                metadatas=[{"paper_id": paper_id, "type": "image",
                            "page": img.get('page', 0)} for img in images],
                ids=[f"{paper_id}_img_{i}" for i in range(len(images))]
            )
            print(f"✅ {len(images)} images indexed with Groq Vision")

        elif images:
            image_summaries = [
                f"Figure from {pdf_path.name}, page {img.get('page', '?')}"
                for img in images
            ]
            img_embeddings = self.embedder.embed(image_summaries)
            self.images_coll.add(
                documents=image_summaries,
                embeddings=img_embeddings,
                metadatas=[{"paper_id": paper_id, "type": "image",
                            "page": img.get('page', 0)} for img in images],
                ids=[f"{paper_id}_img_{i}" for i in range(len(images))]
            )
            print(f"✅ {len(images)} images indexed (vision skipped)")

        # ── 11. TABLES ────────────────────────────────────────────────
        tables = extract_tables(str(pdf_path), max_tables=5)
        if tables:
            table_summaries = []
            for tbl in tables:
                data    = tbl.get('data', [])
                page    = tbl.get('page', 0)
                rows    = tbl.get('rows', 0)
                cols    = tbl.get('cols', 0)
                preview = ""
                if data:
                    headers = [str(c).strip() for c in data[0] if c]
                    if headers:
                        preview = " | ".join(headers[:5])
                summary = (
                    f"Table on page {page} ({rows}x{cols}): {preview}"
                    if preview
                    else f"Table on page {page}: {rows} rows x {cols} columns"
                )
                table_summaries.append(summary)

            tbl_embeddings = self.embedder.embed(table_summaries)
            self.tables_coll.add(
                documents=table_summaries,
                embeddings=tbl_embeddings,
                metadatas=[{
                    "paper_id": paper_id,
                    "page":     tbl['page'],
                    "rows":     tbl.get('rows', 0),
                    "cols":     tbl.get('cols', 0)
                } for tbl in tables],
                ids=[f"{paper_id}_tbl_{i}" for i in range(len(tables))]
            )
            print(f"✅ {len(tables)} tables indexed")

        return {
            "paper_id": paper_id,
            "chunks":   total_chunks,
            "parents":  total_parents,
            "raptor":   len(raptor_nodes),
            "images":   len(images) if images else 0,
            "tables":   len(tables) if tables else 0,
            "metadata": metadata,
        }

    def get_stats(self) -> Dict:
        return {
            "chunks":  self.chunks_coll.count(),
            "parents": self.parents_coll.count(),
            "raptor":  self.raptor_coll.count(),
            "images":  self.images_coll.count(),
            "tables":  self.tables_coll.count(),
        }


if __name__ == "__main__":
    test_data_dir = Path(__file__).resolve().parents[3] / "test_data"
    print(f"📂 PDFs in: {test_data_dir}")
    pipeline = IndexPipeline()
    pdfs = sorted(test_data_dir.glob("*.pdf"))
    print(f"📚 Found {len(pdfs)} PDFs\n")
    for pdf in pdfs:
        stats = pipeline.index_paper(pdf)
        if not stats.get("metadata", {}).get("skipped"):
            print(f"   Title:  {stats['metadata'].get('title', 'N/A')}")
            print(f"   Chunks: {stats['chunks']}")
        print()
    print("=" * 60)
    print("INDEXING COMPLETE")
    print(pipeline.get_stats())