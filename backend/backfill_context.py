# backfill_context.py
import chromadb
import sys
from pathlib import Path

# Fix paths
backend_dir = Path(__file__).resolve().parent
src_dir = backend_dir / "src"
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(src_dir))  # ← this is what was missing

from src.services.indexing.index_pipeline import IndexPipeline

chroma = chromadb.HttpClient('localhost', 8000)
raptor_coll = chroma.get_collection("raptor")
pipeline = IndexPipeline()

results = raptor_coll.get(include=["metadatas", "documents"])
paper_map = {}
for doc, meta in zip(results["documents"], results["metadatas"]):
    pid = meta.get("paper_id")
    if pid:
        if pid not in paper_map:
            paper_map[pid] = []
        paper_map[pid].append({
            "summary": doc,
            "level": meta.get("level", 0)
        })

print(f"Found {len(paper_map)} papers to backfill")

for pid, nodes in paper_map.items():
    print(f"\n⏳ {pid}...")
    context = pipeline._detect_paper_context(pid, nodes)
    pipeline._save_context_to_postgres(pid, context)

print("\n✅ Backfill complete")