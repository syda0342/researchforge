"""
Reindex images for all 15 papers with real Groq vision summaries.
Run from: D:\\researchforge\\backend
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import chromadb
from services.ingestion.figure_extractor import extract_images
from services.indexing.embedder import Embedder
from services.llm.client import vision_analyze

PAPERS = [
    "albert", "attention", "bart", "bert", "clip",
    "deberta", "distilbert", "gpt3_fewshot", "instructgpt",
    "llama2", "longformer", "roberta", "t5", "vit", "xlnet"
]

VISION_PROMPT = (
    "Describe this research paper figure in 1-2 technical sentences (max 80 words). "
    "Focus on what it shows: graph type, architecture diagram, results visualization, "
    "or data representation. Be specific and technical."
)

client     = chromadb.HttpClient(host='localhost', port=8000)
images_coll = client.get_or_create_collection("images")
embedder   = Embedder()

total_done, total_skipped, total_failed = 0, 0, 0

print("=" * 60)
print("🖼️  REINDEXING IMAGES WITH GROQ VISION")
print("=" * 60)

for paper_id in PAPERS:
    pdf_path = Path(f"test_data/{paper_id}.pdf")
    if not pdf_path.exists():
        print(f"\n❌ {paper_id}.pdf not found — skipping")
        continue

    print(f"\n📄 {paper_id}")

    # ── Delete existing image entries ──────────────────────────────
    existing = images_coll.get(
        where={"paper_id": {"$eq": paper_id}},
        include=[]
    )
    if existing["ids"]:
        images_coll.delete(ids=existing["ids"])
        print(f"   🗑️  Deleted {len(existing['ids'])} old image entries")

    # ── Extract images from PDF ────────────────────────────────────
    images = extract_images(str(pdf_path), max_images=5)
    if not images:
        print(f"   ⚠️  No images found")
        total_skipped += 1
        continue

    print(f"   🔍 {len(images)} images found — running vision...")

    summaries, metadatas, ids = [], [], []

    for i, img in enumerate(images):
        try:
            summary = vision_analyze(img['bytes'], VISION_PROMPT)
            if not summary or len(summary) < 15:
                raise ValueError("Summary too short")
            print(f"      ✅ img {i+1}: {summary[:65]}...")
            summaries.append(summary)
            time.sleep(1)  # stay within 30 RPM

        except Exception as e:
            fallback = f"Figure from {pdf_path.name}, page {img.get('page', '?')}"
            print(f"      ⚠️  img {i+1} failed ({str(e)[:50]}) — using fallback")
            summaries.append(fallback)

        metadatas.append({
            "paper_id": paper_id,
            "type":     "image",
            "page":     img.get('page', 0)
        })
        ids.append(f"{paper_id}_img_{i}")

    # ── Embed + upload ─────────────────────────────────────────────
    embeddings = embedder.embed(summaries)
    images_coll.add(
        documents=summaries,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids
    )
    print(f"   ✅ {len(summaries)} images reindexed with vision")
    total_done += len(summaries)

print("\n" + "=" * 60)
print(f"✅ Total images reindexed : {total_done}")
print(f"⏭️  Papers with no images  : {total_skipped}")
print(f"📊 images collection count: {images_coll.count()}")
print("=" * 60)
