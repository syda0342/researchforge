"""
Reindex selected papers with page number estimation.
Run from: D:\researchforge\backend\src
Usage: python reindex_with_pages.py
"""
import sys
import chromadb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from services.indexing.index_pipeline import IndexPipeline

PDF_DIR = Path(__file__).resolve().parents[1] / "test_data"

PAPERS_TO_REINDEX = [
    "bert",
    "roberta",
    "distilbert",
    "attention",
    "longformer",
    "llama2",
    "gpt3_fewshot",
    "instructgpt",
    "albert",
    "clip",
]


def main():
    print("=" * 60)
    print("REINDEX WITH PAGE NUMBERS")
    print(f"PDF directory: {PDF_DIR}")
    print("=" * 60)

    print("\nPDFs found in test_data:")
    if PDF_DIR.exists():
        for f in sorted(PDF_DIR.glob("*.pdf")):
            print(f"  {f.name}")
    else:
        print(f"  ❌ Directory not found: {PDF_DIR}")
        return

    print()

    pipeline = IndexPipeline()

    # Temporarily patch _is_already_indexed to always return False
    # so the pipeline reindexes even if the paper exists
    pipeline._is_already_indexed = lambda paper_id: False

    for paper_id in PAPERS_TO_REINDEX:
        pdf_path = PDF_DIR / f"{paper_id}.pdf"

        if not pdf_path.exists():
            matches = list(PDF_DIR.glob(f"*{paper_id}*.pdf"))
            if matches:
                pdf_path = matches[0]
                print(f"\n📄 Matched '{paper_id}' → {pdf_path.name}")
            else:
                print(f"\n⚠️  No PDF found for '{paper_id}' — skipping")
                continue

        print(f"\n{'='*60}")
        print(f"🔄 Reindexing: {pdf_path.name}")
        print(f"{'='*60}")

        try:
            stats = pipeline.index_paper(pdf_path)
            print(f"✅ Done: {stats['chunks']} chunks | {stats['parents']} parents | {stats['raptor']} raptor")
        except Exception as e:
            print(f"❌ Failed: {e}")

    print("\n" + "=" * 60)
    print("✅ REINDEX COMPLETE — restart backend to pick up new metadata")
    print("=" * 60)


if __name__ == "__main__":
    main()