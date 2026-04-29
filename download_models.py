"""Download embedding models for offline use"""
from sentence_transformers import SentenceTransformer
import os

# Create models directory
MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODELS_DIR, exist_ok=True)

print("📦 Downloading models to:", os.path.abspath(MODELS_DIR))
print("=" * 60)

# Download embedding model (~80MB)
print("\n1️⃣ Downloading embedding model: all-MiniLM-L6-v2")
print("   This may take a few minutes...")
embedding_model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
embedding_model.save(os.path.join(MODELS_DIR, "all-MiniLM-L6-v2"))
print("   ✅ Embedding model downloaded successfully!")

# Download reranker model (~80MB)
print("\n2️⃣ Downloading reranker model: ms-marco-MiniLM-L-6-v2")
print("   This may take a few minutes...")
reranker_model = SentenceTransformer('cross-encoder/ms-marco-MiniLM-L-6-v2')
reranker_model.save(os.path.join(MODELS_DIR, "ms-marco-MiniLM-L-6-v2"))
print("   ✅ Reranker model downloaded successfully!")

print("\n" + "=" * 60)
print("🎉 All models downloaded successfully!")
print(f"📁 Models saved to: {os.path.abspath(MODELS_DIR)}")
