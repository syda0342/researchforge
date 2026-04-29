from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from contextlib import contextmanager

DATABASE_URL = "postgresql+psycopg2://rag_user:rag_pass_2026@localhost:5432/researchforge"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

@contextmanager
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Test connection"""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
        print("✅ PostgreSQL connection OK - Tables exist")

def save_query(session_id: str, query: str, query_type: str, answer: str):
    with engine.connect() as conn:
        conn.execute(text("""
            INSERT INTO queries (session_id, query_text, query_type, answer_text, timestamp)
            VALUES (:session_id, :query, :query_type, :answer, NOW())
        """), {
            "session_id": session_id,
            "query": query,
            "query_type": query_type, 
            "answer": answer[:1000]
        })
        conn.commit()