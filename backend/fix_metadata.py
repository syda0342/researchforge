"""
Fix metadata for ALL indexed papers.
Run from: D:\\researchforge\\backend
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import chromadb
from services.ingestion.pdf_parser import PDFParser
from services.ingestion.metadata_extractor import MetadataExtractor

ALL_PAPERS = [
    "albert", "attention", "bart", "bert", "clip",
    "deberta", "distilbert", "gpt3_fewshot", "instructgpt",
    "llama2", "longformer", "roberta", "t5", "vit", "xlnet"
]

client    = chromadb.HttpClient(host='localhost', port=8000)
chunks    = client.get_collection("chunks")
parents   = client.get_collection("parents")
parser    = PDFParser()
extractor = MetadataExtractor()

results_log = []

for paper_id in ALL_PAPERS:
    pdf_path = Path(f"test_data/{paper_id}.pdf")
    if not pdf_path.exists():
        print(f"❌ {paper_id}.pdf not found, skipping")
        continue

    print(f"\n🔄 {paper_id}")
    parsed   = parser.parse(str(pdf_path))
    metadata = extractor.extract(parsed['text'], pdf_path.name)

    title   = str(metadata.get('title')   or 'Unknown')
    authors = ", ".join(metadata.get('authors') or []) or 'Unknown'
    year    = int(metadata.get('year') or 0)
    venue   = str(metadata.get('venue')   or '')
    keywords= ", ".join(metadata.get('keywords') or []) or ''

    print(f"   Title:   {title[:70]}")
    print(f"   Authors: {authors[:80]}")
    print(f"   Year:    {year}  Venue: {venue}")

    patch = {
        "title": title, "authors": authors,
        "year": year, "venue": venue, "keywords": keywords
    }

    # Update chunks
    res = chunks.get(where={"paper_id": {"$eq": paper_id}}, include=["metadatas"])
    if res["ids"]:
        updated = [{**m, **patch} for m in res["metadatas"]]
        chunks.update(ids=res["ids"], metadatas=updated)
        print(f"   ✅ {len(res['ids'])} chunks updated")

    # Update parents
    res = parents.get(where={"paper_id": {"$eq": paper_id}}, include=["metadatas"])
    if res["ids"]:
        updated = [{**m, **patch} for m in res["metadatas"]]
        parents.update(ids=res["ids"], metadatas=updated)
        print(f"   ✅ {len(res['ids'])} parents updated")

    results_log.append((paper_id, title, authors[:60], year))

print("\n" + "="*60)
print("📊 FINAL METADATA SUMMARY")
print("="*60)
for pid, t, a, y in results_log:
    print(f"  {pid:<20} | {y} | {t[:40]}")
print("="*60)
