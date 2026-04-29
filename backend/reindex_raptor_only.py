"""
Re-index RAPTOR with LLM summaries
Deletes old collection and rebuilds with quality summaries
"""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import chromadb
from services.indexing.index_pipeline import IndexPipeline

def main():
    print("\n" + "="*60)
    print("🌲 RAPTOR RE-INDEXING")
    print("="*60)
    
    # Connect to ChromaDB
    client = chromadb.HttpClient(host='localhost', port=8000)
    
    # Delete old RAPTOR collection
    print("\n🗑️  Deleting old RAPTOR collection...")
    try:
        client.delete_collection("raptor")
        print("✅ Old RAPTOR deleted")
    except:
        print("⚠️  No old collection found")
    
    # Create fresh collection
    client.get_or_create_collection("raptor")
    print("✅ Fresh RAPTOR collection created\n")
    
    # Re-index all papers
    pipeline = IndexPipeline()
    
    papers = [
        Path("test_data/attention.pdf"),
        Path("test_data/bert.pdf"),
        Path("test_data/gpt3_fewshot.pdf")
    ]
    
    for pdf_path in papers:
        if not pdf_path.exists():
            print(f"❌ {pdf_path} not found, skipping")
            continue
        
        print(f"\n{'='*60}")
        print(f"📄 Re-indexing RAPTOR for: {pdf_path.name}")
        print("="*60)
        
        # This will now use LLM (updated raptor.py)
        stats = pipeline.index_paper(pdf_path)
        
        print(f"\n✅ {pdf_path.name}:")
        print(f"   RAPTOR nodes: {stats['raptor']}")
    
    # Final stats
    print("\n" + "="*60)
    print("📊 FINAL RAPTOR STATS")
    print("="*60)
    
    raptor_coll = client.get_collection("raptor")
    total = raptor_coll.count()
    print(f"Total RAPTOR nodes: {total}")
    
    # Test quality
    print("\n🧪 Sampling quality...")
    sample = raptor_coll.get(limit=3, include=['documents', 'metadatas'])
    
    for i, doc in enumerate(sample['documents'], 1):
        meta = sample['metadatas'][i-1]
        print(f"\nSample {i} ({meta['paper_id']}, Level {meta['level']}):")
        print(f"  {doc[:200]}...")
        
        if len(doc) > 100 and "truncated" not in doc.lower():
            print("  ✅ Looks good!")
    
    print("\n" + "="*60)
    print("✅ RAPTOR RE-INDEXING COMPLETE")
    print("="*60 + "\n")

if __name__ == "__main__":
    main()  