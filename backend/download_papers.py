"""
Download 12 new research papers to test_data/
Run: python download_papers.py
"""
import os
import urllib.request
import time

PAPERS = [
    # ---- Transformers & Architecture ----
    {
        "id": "roberta",
        "title": "RoBERTa: Robustly Optimized BERT",
        "url": "https://arxiv.org/pdf/1907.11692.pdf",
        "filename": "roberta.pdf"
    },
    {
        "id": "xlnet",
        "title": "XLNet: Generalized Autoregressive Pretraining",
        "url": "https://arxiv.org/pdf/1906.08237.pdf",
        "filename": "xlnet.pdf"
    },
    {
        "id": "t5",
        "title": "T5: Exploring Limits of Transfer Learning",
        "url": "https://arxiv.org/pdf/1910.10683.pdf",
        "filename": "t5.pdf"
    },
    {
        "id": "albert",
        "title": "ALBERT: A Lite BERT",
        "url": "https://arxiv.org/pdf/1909.11942.pdf",
        "filename": "albert.pdf"
    },
    {
        "id": "distilbert",
        "title": "DistilBERT: Smaller, Faster, Cheaper BERT",
        "url": "https://arxiv.org/pdf/1910.01108.pdf",
        "filename": "distilbert.pdf"
    },
    # ---- Efficient Transformers ----
    {
        "id": "longformer",
        "title": "Longformer: Long-Document Transformer",
        "url": "https://arxiv.org/pdf/2004.05150.pdf",
        "filename": "longformer.pdf"
    },
    {
        "id": "bart",
        "title": "BART: Denoising Seq-to-Seq Pretraining",
        "url": "https://arxiv.org/pdf/1910.13461.pdf",
        "filename": "bart.pdf"
    },
    {
        "id": "deberta",
        "title": "DeBERTa: Decoding-Enhanced BERT",
        "url": "https://arxiv.org/pdf/2006.03654.pdf",
        "filename": "deberta.pdf"
    },
    # ---- Multimodal & Vision ----
    {
        "id": "vit",
        "title": "ViT: Image Recognition at Scale",
        "url": "https://arxiv.org/pdf/2010.11929.pdf",
        "filename": "vit.pdf"
    },
    {
        "id": "clip",
        "title": "CLIP: Learning Transferable Visual Models",
        "url": "https://arxiv.org/pdf/2103.00020.pdf",
        "filename": "clip.pdf"
    },
    # ---- Modern LLMs ----
    {
        "id": "llama2",
        "title": "Llama 2: Open Foundation Models",
        "url": "https://arxiv.org/pdf/2307.09288.pdf",
        "filename": "llama2.pdf"
    },
    {
        "id": "instructgpt",
        "title": "InstructGPT: Training with Human Feedback",
        "url": "https://arxiv.org/pdf/2203.02155.pdf",
        "filename": "instructgpt.pdf"
    }
]

def download_papers(output_dir="test_data"):
    os.makedirs(output_dir, exist_ok=True)
    
    # Check existing papers
    existing = [f.replace(".pdf", "") for f in os.listdir(output_dir) if f.endswith(".pdf")]
    print(f"📚 Already have: {existing}\n")
    
    downloaded = 0
    skipped = 0
    failed = []
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Research Paper Downloader)"
    }
    
    for paper in PAPERS:
        filepath = os.path.join(output_dir, paper["filename"])
        
        # Skip if already downloaded
        if paper["id"] in existing:
            print(f"⏭️  Skipping {paper['id']} (already exists)")
            skipped += 1
            continue
        
        print(f"⬇️  Downloading: {paper['title']}")
        print(f"   URL: {paper['url']}")
        
        try:
            req = urllib.request.Request(paper["url"], headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                with open(filepath, "wb") as f:
                    f.write(response.read())
            
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            print(f"   ✅ Saved: {paper['filename']} ({size_mb:.1f} MB)")
            downloaded += 1
            
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            failed.append(paper["id"])
        
        # Be polite to arXiv servers
        time.sleep(2)
    
    print(f"\n{'='*50}")
    print(f"✅ Downloaded: {downloaded} papers")
    print(f"⏭️  Skipped:    {skipped} papers (already existed)")
    print(f"❌ Failed:     {len(failed)} papers: {failed}")
    print(f"\n📂 All papers in: {output_dir}/")
    print(f"📊 Total papers: {len(os.listdir(output_dir))}")


if __name__ == "__main__":
    download_papers()
