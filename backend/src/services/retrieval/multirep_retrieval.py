"""
Multi-Rep Retrieval: Expand child chunks to parent documents
"""
from typing import List
from langchain.schema import Document
import chromadb


class MultiRepRetriever:
    def __init__(self, chroma_client: chromadb.HttpClient):
        self.chroma = chroma_client
    
    def expand_to_parents(self, child_docs: List[Document]) -> List[Document]:
        """Expand children to parents by reconstructing correct parent IDs"""
        
        # Extract parent_ids and paper_ids from child metadata
        parent_queries = []
        for doc in child_docs:
            if hasattr(doc, 'metadata') and doc.metadata:
                parent_id = doc.metadata.get('parent_id')
                paper_id = doc.metadata.get('paper_id')
                
                if parent_id and paper_id:
                    # Reconstruct correct format: {paper_id}_{parent_id}
                    # e.g., parent_0 → attention_parent_0
                    correct_parent_id = f"{paper_id}_{parent_id}"
                    
                    if correct_parent_id not in parent_queries:
                        parent_queries.append(correct_parent_id)
        
        print(f"  🔍 Reconstructed {len(parent_queries)} parent IDs from {len(child_docs)} chunks")
        
        if not parent_queries:
            print(f"  ⚠️ No valid parent_ids found in chunk metadata!")
            return []
        
        # Query parents collection
        try:
            parents_coll = self.chroma.get_collection("parents")
            
            # ChromaDB get() with exact IDs
            result = parents_coll.get(
                ids=parent_queries,
                include=["documents", "metadatas"]
            )
            
            print(f"  📦 ChromaDB returned {len(result.get('ids', []))} parents")
            
            if not result['ids']:
                print(f"  ⚠️ No matching parents found")
                print(f"     Tried IDs: {parent_queries[:3]}...")
                return []
            
            parent_docs = []
            for doc_id, doc_text, meta in zip(
                result['ids'], 
                result['documents'], 
                result['metadatas']
            ):
                parent_docs.append(
                    Document(
                        page_content=doc_text, 
                        metadata={**meta, 'doc_id': doc_id, 'source': 'parent'}
                    )
                )
            
            print(f"  ✅ Retrieved {len(parent_docs)} parent documents")
            return parent_docs
        
        except Exception as e:
            print(f"  ❌ Parent retrieval failed: {e}")
            import traceback
            traceback.print_exc()
            return []
