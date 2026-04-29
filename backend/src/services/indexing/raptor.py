"""
RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval
(Lance Martin Notebook 13)
Build hierarchical summaries via clustering + LLM summarization

UPDATED: Now uses LLM for quality summaries instead of truncation
"""
from typing import List, Dict
from langchain.schema import Document
from sklearn.cluster import KMeans
import numpy as np


def build_raptor_tree(
    chunks: List[Document],
    embedder,
    levels: int = 3,
    clusters_per_level: int = 5,
    use_llm: bool = True  # NEW: Enable/disable LLM
) -> List[Dict]:
    """
    Build RAPTOR tree: cluster chunks → summarize → embed → repeat
    
    Args:
        chunks: Base-level chunks
        embedder: Embedder instance
        levels: Tree depth (0=leaf, 1=mid, 2=root)
        clusters_per_level: K for K-means
        use_llm: If True, use LLM for summaries. If False, use truncation.
        
    Returns:
        List of dicts: {"summary": str, "level": int, "cluster_id": int}
    """
    all_nodes = []
    current_chunks = chunks
    
    for level in range(levels):
        print(f"   Building RAPTOR level {level}...")
        
        # Get embeddings for current level
        texts = [c.page_content if isinstance(c, Document) else c for c in current_chunks]
        embeddings = embedder.embed(texts)
        embeddings_array = np.array(embeddings)
        
        # K-means clustering
        n_clusters = min(clusters_per_level, len(current_chunks))
        if n_clusters < 2:
            break
            
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = kmeans.fit_predict(embeddings_array)
        
        # Summarize each cluster
        level_summaries = []
        for cluster_id in range(n_clusters):
            cluster_indices = np.where(labels == cluster_id)[0]
            cluster_texts = [texts[i] for i in cluster_indices]
            
            # Combine cluster chunks
            combined = "\n\n".join(cluster_texts[:10])  # Max 10 chunks per cluster
            
            # Summarize with LLM or truncation
            summary = summarize_cluster(combined, level, use_llm=use_llm)
            
            all_nodes.append({
                "summary": summary,
                "level": level,
                "cluster_id": cluster_id,
                "source_count": len(cluster_indices)
            })
            
            level_summaries.append(summary)
        
        # Next level uses summaries
        current_chunks = level_summaries
    
    return all_nodes


def summarize_cluster(text: str, level: int, use_llm: bool = True) -> str:
    """
    Summarize cluster of chunks
    
    Args:
        text: Combined text from cluster
        level: RAPTOR level (0, 1, 2)
        use_llm: If True, use LLM. If False, use simple truncation.
    
    Returns:
        Summary string
    """
    if not use_llm:
        return _truncate_summary(text)
    
    # LLM-based summarization
    try:
        import time
        # ✅ CORRECT IMPORT - matches your client.py
        from ..llm.client import chat as llm_chat
        
        # Build level-specific prompt
        if level == 0:
            # Base level: Extract key concepts
            prompt = f"""Summarize the following research content into a coherent paragraph (100-150 words).
Focus on the main concepts, methods, and key findings. Be specific and technical.

Content:
{text[:2000]}

Concise summary:"""
        
        elif level == 1:
            # Mid level: Synthesize themes
            prompt = f"""Synthesize the following research summaries into a single coherent paragraph (100-150 words).
Identify common themes, methodologies, and overarching findings.

Summaries:
{text[:2000]}

Synthesis:"""
        
        else:  # level == 2
            # Top level: High-level overview
            prompt = f"""Create a high-level overview of this research (100-150 words).
Capture the main contributions, approach, and significance.

Content:
{text[:2000]}

Overview:"""
        
        # ✅ Call your chat function (matches client.py signature)
        response = llm_chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200
        )
        
        # ✅ Rate limiting: 30 RPM for llama-3.1-8b-instant = 2 sec/call
        time.sleep(2.5)  # Slightly conservative
        
        summary = response.strip()
        
        # Validation: Ensure quality
        if len(summary) < 50:
            print(f"      ⚠️  LLM summary too short ({len(summary)} chars), using fallback")
            return _truncate_summary(text)
        
        # Check it's not echoing the prompt
        if "Summarize the following" in summary or "Content:" in summary:
            print(f"      ⚠️  LLM echoed prompt, using fallback")
            return _truncate_summary(text)
        
        print(f"      ✅ LLM summary: {len(summary)} chars")
        return summary
        
    except Exception as e:
        print(f"      ⚠️  LLM summarization failed: {str(e)[:80]}...")
        print(f"      Using truncation fallback")
        return _truncate_summary(text)


def _truncate_summary(text: str) -> str:
    """
    Fallback: Simple truncation (original behavior)
    Used when LLM fails or use_llm=False
    """
    max_length = 500
    if len(text) <= max_length:
        return text
    
    # Truncate at sentence boundary
    truncated = text[:max_length]
    last_period = truncated.rfind('.')
    if last_period > 300:  # Keep if reasonable
        return truncated[:last_period + 1]
    
    return truncated + "..."


# Test
if __name__ == "__main__":
    print("✅ RAPTOR module loaded (run via index_pipeline.py)")