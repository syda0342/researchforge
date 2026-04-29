from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
load_dotenv()
import uvicorn
import sys
import os
import traceback
import uuid
import shutil
import json
from pathlib import Path
from contextlib import asynccontextmanager

# Fix paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# Database
try:
    from db.postgresql import init_db, engine
    from sqlalchemy import text
except ImportError:
    def init_db():
        print("⚠️ postgresql.py not found")
    engine = None

# ProductionRAG
RAG_AVAILABLE = False
try:
    from services.retrieval.production_rag import ProductionRAG
    RAG_AVAILABLE = True
    print("✅ ProductionRAG loaded")
except ImportError:
    print("❌ ProductionRAG not found")

# AGENTS
try:
    from services.agents import OrchestratorAgent, DiscoveryAgent, TimelineAgent
    print("✅ Agents loaded")
except ImportError as e:
    print(f"❌ Agents import failed: {e}")

# IndexPipeline
INDEX_AVAILABLE = False
try:
    from services.indexing.index_pipeline import IndexPipeline
    INDEX_AVAILABLE = True
    print("✅ IndexPipeline loaded")
except ImportError as e:
    print(f"❌ IndexPipeline not available: {e}")

# Lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

# Create app
app = FastAPI(title="Research Orchestrator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agents
orchestrator = OrchestratorAgent()
discovery = DiscoveryAgent()
timeline = TimelineAgent()

# Initialize indexing pipeline
index_pipeline = None
if INDEX_AVAILABLE:
    try:
        index_pipeline = IndexPipeline()
        print("✅ IndexPipeline ready")
    except Exception as e:
        print(f"⚠️ IndexPipeline init failed: {e}")

# Upload directory
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "test_data"
UPLOAD_DIR.mkdir(exist_ok=True)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "postgres": "ready",
        "rag": RAG_AVAILABLE,
        "agents": "ready"
    }


class ChatRequest(BaseModel):
    query: str
    session_id: str = None


def save_query(session_id: str, query: str, query_type: str, answer: str, citations: list = None):
    """Save to PostgreSQL with session auto-creation"""
    try:
        if engine:
            import uuid as uuid_module
            
            try:
                uuid_module.UUID(session_id)
                real_session_id = session_id
            except ValueError:
                real_session_id = str(uuid_module.uuid5(uuid_module.NAMESPACE_DNS, session_id))
                print(f"  🔄 Converted session_id to UUID: {real_session_id[:13]}...")
            
            with engine.connect() as conn:
                # CREATE SESSION
                conn.execute(text("""
                    INSERT INTO sessions (session_id, user_id, title, created_at)
                    VALUES (:session_id, NULL, :title, NOW())
                    ON CONFLICT (session_id) DO NOTHING
                """), {
                    "session_id": real_session_id,
                    "title": query[:50]
                })
                
                # SAVE QUERY
                conn.execute(text("""
                    INSERT INTO queries (
                        query_id, session_id, query_text, query_type, 
                        answer_text, papers_used, concepts_extracted, timestamp
                    )
                    VALUES (
                        :query_id, :session_id, :query, :query_type, 
                        :answer, :papers_used, :concepts_extracted, NOW()
                    )
                """), {
                    "query_id": str(uuid_module.uuid4()),
                    "session_id": real_session_id,
                    "query": query,
                    "query_type": query_type,
                    "answer": answer[:1000],
                    "papers_used": json.dumps(citations) if citations else "[]",
                    "concepts_extracted": []
                })
                conn.commit()
                print(f"✅ Saved to PostgreSQL: session={real_session_id[:8]}...")
    except Exception as e:
        print(f"⚠️ PostgreSQL save failed: {e}")


@app.post("/chat")
async def chat(request: ChatRequest):
    print(f"🧭 ORCHESTRATOR: {request.query}")
    
    try:
        # 1. PRODUCTIONRAG FIRST (to get retrieved docs)
        session_id = request.session_id or str(uuid.uuid4())
        rag_result = {}
        if RAG_AVAILABLE:
            rag = ProductionRAG()
            full_result = rag.answer_question(request.query, session_id=session_id)
            
            # Extract the nested structure
            rag_result = full_result.get("rag", {})
            orch_from_rag = full_result.get("orchestrator", {})
            discovery_from_rag = full_result.get("discovery", {})
            
            print("✅ RAG complete")
            print(f"   Answer length: {len(rag_result.get('answer', ''))}")
            print(f"   Citations: {len(rag_result.get('citations', []))}")
        else:
            rag_result = {"answer": "RAG unavailable", "citations": []}
            orch_from_rag = {}
            discovery_from_rag = {}
        
        # 2. SESSION HANDLING

        
        # 3. TIMELINE
        timeline.record_query(session_id, {
            "query": request.query,
            "type": orch_from_rag.get("query_type", "unknown"),
            "timestamp": "now",
            "answer_summary": rag_result.get("answer", "")[:100]
        })
        
        # 4. SAVE TO DB
        save_query(
            session_id, 
            request.query, 
            orch_from_rag.get("query_type", "unknown"),
            rag_result.get("answer", ""),
            rag_result.get("citations", [])
        )
        
        timeline_data = timeline.get_timeline(session_id)
        
        # 5. BUILD RESPONSE
        response = {
            "orchestrator": orch_from_rag,
            "rag": rag_result,
            "discovery": discovery_from_rag,
            "timeline": timeline_data,
            "session_id": session_id
        }
        
        print(f"📤 RESPONSE STRUCTURE:")
        print(f"   orchestrator.query_type: {orch_from_rag.get('query_type')}")
        print(f"   rag.answer: {rag_result.get('answer', '')[:100]}...")
        print(f"   discovery.methodologies: {len(discovery_from_rag.get('methodologies', []))}")
        print(f"   discovery.findings: {len(discovery_from_rag.get('findings', []))}")
        print(f"   discovery.gaps: {len(discovery_from_rag.get('gaps', []))}")
        
        return response
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        print(traceback.format_exc())
        return {"error": str(e)}


# ============================================
# PAPER MANAGEMENT ENDPOINTS
# ============================================

@app.post("/papers/upload")
async def upload_paper(file: UploadFile = File(...)):
    """Upload a PDF, index it, and store metadata"""
    print(f"\n{'='*60}")
    print(f"📤 UPLOAD REQUEST: {file.filename}")
    print(f"{'='*60}")
    
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    if not index_pipeline:
        raise HTTPException(status_code=503, detail="Indexing pipeline not available")

    # Save file
    file_path = UPLOAD_DIR / file.filename
    try:
        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        print(f"✅ Step 1: File saved to {file_path}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    # Index
    try:
        print(f"⏳ Step 2: Starting indexing...")
        result = index_pipeline.index_paper(file_path)
        print(f"✅ Step 2: Indexing complete")
    except Exception as e:
        print(f"❌ Step 2 FAILED: {e}")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {e}")

    # Save to PostgreSQL
    paper_db_id = 0
    try:
        if engine:
            print(f"⏳ Step 3: Saving to PostgreSQL...")
            metadata = result.get("metadata", {})
            authors = metadata.get("authors", [])
            
            if isinstance(authors, str):
                authors = [a.strip() for a in authors.split(",")]

            with engine.connect() as conn:
                db_result = conn.execute(text("""
                    INSERT INTO papers (filename, title, authors, year, abstract, num_pages, file_path, uploaded_at, indexed, indexed_at)
                    VALUES (:filename, :title, :authors, :year, :abstract, :num_pages, :file_path, NOW(), TRUE, NOW())
                    RETURNING id
                """), {
                    "filename": file.filename,
                    "title": metadata.get("title"),
                    "authors": authors,
                    "year": metadata.get("year"),
                    "abstract": metadata.get("abstract"),
                    "num_pages": None,
                    "file_path": str(file_path),
                })
                paper_db_id = db_result.fetchone()[0]
                conn.commit()
                print(f"✅ Step 3: Saved to PostgreSQL with ID: {paper_db_id}")
    except Exception as e:
        print(f"⚠️ Step 3: PostgreSQL failed: {e}")

    return {
        "paper_id": paper_db_id,
        "filename": file.filename,
        "chunks": result.get("chunks", 0),
        "parents": result.get("parents", 0),
        "raptor": result.get("raptor", 0),
        "images": result.get("images", 0),
        "tables": result.get("tables", 0),
        "metadata": result.get("metadata", {})
    }


@app.get("/papers")
async def list_papers():
    """List all papers from PostgreSQL"""
    print("📋 LIST PAPERS REQUEST")
    
    if not engine:
        print("⚠️ Database engine not available")
        raise HTTPException(status_code=503, detail="Database not available")

    try:
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT id, filename, title, authors, year, abstract, num_pages, file_path, uploaded_at, indexed, indexed_at "
                "FROM papers ORDER BY uploaded_at DESC"
            )).fetchall()

        papers = []
        for row in rows:
            papers.append({
                "id": row[0],
                "filename": row[1],
                "title": row[2],
                "authors": row[3],
                "year": row[4],
                "abstract": row[5],
                "num_pages": row[6],
                "file_path": row[7],
                "uploaded_at": str(row[8]) if row[8] else None,
                "indexed": row[9],
                "indexed_at": str(row[10]) if row[10] else None,
            })
        
        print(f"✅ Returning {len(papers)} papers")
        return papers
        
    except Exception as e:
        print(f"❌ List papers failed: {e}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/papers/{paper_id}")
async def delete_paper(paper_id: int):
    """Delete a paper from ChromaDB and PostgreSQL"""
    print(f"🗑️ DELETE PAPER REQUEST: {paper_id}")
    
    if not index_pipeline:
        raise HTTPException(status_code=503, detail="Indexing pipeline not available")
    
    # Look up filename
    paper_id_str = None
    if engine:
        try:
            with engine.connect() as conn:
                row = conn.execute(text(
                    "SELECT filename FROM papers WHERE id = :id"
                ), {"id": paper_id}).fetchone()
                if row:
                    paper_id_str = Path(row[0]).stem
                    print(f"  Found paper: {paper_id_str}")
        except Exception as e:
            print(f"⚠️ Lookup failed: {e}")

    # Delete from ChromaDB
    if paper_id_str:
        for coll in [
            index_pipeline.chunks_coll,
            index_pipeline.parents_coll,
            index_pipeline.raptor_coll,
            index_pipeline.images_coll,
            index_pipeline.tables_coll,
        ]:
            try:
                coll.delete(where={"paper_id": paper_id_str})
                print(f"  ✅ Deleted from {coll.name}")
            except Exception as e:
                print(f"  ⚠️ Delete from {coll.name} failed: {e}")

    # Delete from PostgreSQL
    if engine:
        try:
            with engine.connect() as conn:
                result = conn.execute(text(
                    "DELETE FROM papers WHERE id = :id"
                ), {"id": paper_id})
                conn.commit()
                if result.rowcount == 0:
                    raise HTTPException(status_code=404, detail="Paper not found")
                print(f"✅ Deleted from PostgreSQL")
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return {"status": "deleted", "paper_id": paper_id}


@app.get("/stats")
async def get_stats():
    """Get ChromaDB collection counts"""
    if not index_pipeline:
        raise HTTPException(status_code=503, detail="Indexing pipeline not available")

    try:
        return index_pipeline.get_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)