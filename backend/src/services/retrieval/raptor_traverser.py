"""
RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval
"""
from typing import List
from langchain.schema import Document
import chromadb


def query_raptor_tree(chroma_client: chromadb.HttpClient, query: str, k: int = 3) -> List[Document]:
    """Query RAPTOR hierarchical summaries"""
    
    try:
        # Try "raptor" first (actual collection name), then "raptor_summaries"
        raptor_coll = None
        try:
            raptor_coll = chroma_client.get_collection("raptor")
        except:
            raptor_coll = chroma_client.get_collection("raptor_summaries")
        
        result = raptor_coll.query(
            query_texts=[query],
            n_results=k,
            include=["documents", "metadatas", "distances"]
        )
        
        docs = []
        if result['documents'] and result['documents'][0]:
            for doc_text, meta in zip(result['documents'][0], result['metadatas'][0]):
                docs.append(Document(
                    page_content=doc_text, 
                    metadata={**meta, 'source': 'raptor'}
                ))
        
        print(f"  🌲 RAPTOR retrieved {len(docs)} summaries")
        return docs
        
    except Exception as e:
        print(f"  ⚠️ RAPTOR query failed: {e}")
        return []
