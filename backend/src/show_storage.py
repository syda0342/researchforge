import chromadb
import json
import subprocess

print("=" * 60)
print("RESEARCHFORGE — STORAGE LAYER DEMO")
print("=" * 60)

# ChromaDB 
print("\n📦 CHROMADB (Vector Store)")
print("-" * 40)
c = chromadb.HttpClient(host='localhost', port=8000)
for name in ["chunks", "parents", "raptor", "images", "tables"]:
    try:
        coll = c.get_collection(name)
        print(f"  {name:10} → {coll.count():,} vectors")
    except:
        print(f"  {name:10} → not found")

print("\n  Sample chunk from BERT:")
try:
    r = c.get_collection("chunks").get(
        where={"paper_id": {"$eq": "bert"}},
        limit=1,
        include=["documents", "metadatas"]
    )
    m = r["metadatas"][0]
    print(f"    title  : {m.get('title','')[:50]}")
    print(f"    page   : {m.get('page','?')}")
    print(f"    authors: {m.get('authors','')[:40]}")
    print(f"    text   : {r['documents'][0][:120]}...")
except Exception as e:
    print(f"    error: {e}")

# ── PostgreSQL ────────────────────────────────────────────────
print("\n🗄️  POSTGRESQL (Permanent Metadata)")
print("-" * 40)
try:
    import sqlalchemy
    from sqlalchemy import create_engine, text
    from dotenv import load_dotenv
    import os
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.connect() as conn:
        papers = conn.execute(text(
            "SELECT id, filename, year FROM papers ORDER BY id LIMIT 5"
        )).fetchall()
        print(f"  Papers table — showing first 5:")
        for p in papers:
            print(f"    [{p[0]}] {p[1][:40]:40} {p[2] or '----'}")

        count = conn.execute(text("SELECT COUNT(*) FROM queries")).scalar()
        print(f"\n  Queries logged: {count} total")

        recent = conn.execute(text(
            "SELECT query_type, LEFT(query_text,45) FROM queries ORDER BY timestamp DESC LIMIT 3"
        )).fetchall()
        print(f"  Last 3 queries:")
        for q in recent:
            print(f"    [{q[0]:12}] {q[1]}")
except Exception as e:
    print(f"  error: {e}")

# ── Redis ─────────────────────────────────────────────────────
print("\n⚡ REDIS (Session Memory)")
print("-" * 40)
try:
    import redis
    r = redis.Redis(host='localhost', port=6379, decode_responses=True)
    keys = r.keys("session:*")
    print(f"  Active sessions: {len(keys)}")
    for key in keys[:3]:
        turns = r.lrange(key, 0, -1)
        ttl   = r.ttl(key)
        print(f"  {key[:30]} → {len(turns)} turns | TTL: {ttl}s")
        if turns:
            last = json.loads(turns[-1])
            print(f"    Last query  : {last.get('query','')[:50]}")
            papers_used = last.get('papers_used', [])
            if papers_used:
                pids = [p.get('paper_id','') if isinstance(p,dict) else p for p in papers_used]
                print(f"    Papers used : {pids}")
except Exception as e:
    print(f"  error: {e}")

print("\n" + "=" * 60)