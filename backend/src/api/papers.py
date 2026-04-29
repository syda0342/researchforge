"""
Papers API Endpoints
Handles paper upload, listing, and deletion
"""
from fastapi import APIRouter, HTTPException, UploadFile, File
from pathlib import Path
import shutil
import traceback
from sqlalchemy import text

router = APIRouter(prefix="/papers", tags=["papers"])

# Get dependencies from parent
from ..db.postgresql import engine
from ..services.indexing.index_pipeline import IndexPipeline

# Upload directory
UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "test_data"
UPLOAD_DIR.mkdir(exist_ok=True)

# Initialize indexing pipeline
index_pipeline = None
try:
    index_pipeline = IndexPipeline()
    print("✅ IndexPipeline ready in papers.py")
except Exception as e:
    print(f"⚠️ IndexPipeline init failed in papers.py: {e}")


@router.post("/upload")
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

    # Index the paper
    try:
        print(f"⏳ Step 2: Starting indexing...")
        result = index_pipeline.index_paper(file_path)
        print(f"✅ Step 2: Indexing complete")
    except Exception as e:
        print(f"❌ Step 2 FAILED: {e}")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {e}")

    # Save to PostgreSQL
    paper_db_id = None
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
        print(f"⚠️ Step 3: PostgreSQL save failed: {e}")
        paper_db_id = 0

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


@router.get("/")
async def list_papers():
    """List all papers from PostgreSQL"""
    if not engine:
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
        return papers
    except Exception as e:
        print(f"❌ List papers failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{paper_id}")
async def delete_paper(paper_id: int):
    """Delete a paper from ChromaDB and PostgreSQL"""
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
            except Exception as e:
                print(f"⚠️ ChromaDB delete from {coll.name} failed: {e}")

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
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return {"status": "deleted", "paper_id": paper_id}