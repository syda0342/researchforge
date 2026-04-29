"""
Sync ALL papers from ChromaDB to PostgreSQL (handles any number)
Run from: d:/researchforge/backend/
"""

import chromadb
from sqlalchemy import create_engine, text
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv('.env')

# ChromaDB connection
chroma_client = chromadb.HttpClient(host='localhost', port=8000)

# PostgreSQL connection
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/researchforge')
engine = create_engine(DATABASE_URL)

def sync_all_papers():
    """Find ALL papers in ChromaDB and add to PostgreSQL"""
    
    print("🔍 Checking ChromaDB collections...")
    
    try:
        chunks = chroma_client.get_collection("chunks")
        all_data = chunks.get(include=['metadatas'])
        
        # Extract unique paper_ids with their metadata
        papers_info = {}
        for metadata in all_data['metadatas']:
            if metadata and 'paper_id' in metadata:
                paper_id = metadata['paper_id']
                if paper_id not in papers_info:
                    papers_info[paper_id] = {
                        'filename': metadata.get('filename', f'{paper_id}.pdf'),
                        'title': metadata.get('title', paper_id.replace('_', ' ').title()),
                        'year': metadata.get('year'),
                        'page': metadata.get('page'),
                    }
        
        print(f"✅ Found {len(papers_info)} papers in ChromaDB:")
        for i, paper_id in enumerate(sorted(papers_info.keys()), 1):
            print(f"   {i}. {paper_id} - {papers_info[paper_id]['title']}")
        
    except Exception as e:
        print(f"❌ Error reading ChromaDB: {e}")
        return
    
    print(f"\n📝 Adding {len(papers_info)} papers to PostgreSQL...")
    
    added = 0
    skipped = 0
    
    with engine.connect() as conn:
        for paper_id, info in papers_info.items():
            # Check if exists
            result = conn.execute(
                text("SELECT id FROM papers WHERE filename = :filename"),
                {"filename": info['filename']}
            )
            existing = result.fetchone()
            
            if existing:
                print(f"⏭️  {paper_id} already exists (skipping)")
                skipped += 1
                continue
            
            # Insert with whatever metadata we have
            try:
                conn.execute(text("""
                    INSERT INTO papers 
                    (filename, title, authors, year, abstract, num_pages, file_path, indexed, indexed_at, uploaded_at)
                    VALUES 
                    (:filename, :title, :authors, :year, :abstract, :num_pages, :file_path, true, NOW(), NOW())
                """), {
                    'filename': info['filename'],
                    'title': info['title'],
                    'authors': [],  # ChromaDB doesn't store this in chunks
                    'year': info.get('year'),
                    'abstract': f'Research paper indexed from ChromaDB',
                    'num_pages': None,
                    'file_path': f'd:/researchforge/backend/test_data/{info["filename"]}',
                })
                conn.commit()
                print(f"✅ Added {paper_id}")
                added += 1
            except Exception as e:
                print(f"❌ Error adding {paper_id}: {e}")
    
    print(f"\n🎉 Sync complete!")
    print(f"   ✅ Added: {added} papers")
    print(f"   ⏭️  Skipped: {skipped} papers (already existed)")
    print(f"\n📋 Total papers in database: {added + skipped}")
    print("🔄 Refresh your frontend to see all papers!")

if __name__ == '__main__':
    sync_all_papers()