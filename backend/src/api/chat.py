"""
Chat API endpoint
"""
import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter()

# Lazy init — avoids startup crash if services aren't ready
_rag = None
_session_manager = None


def get_rag():
    global _rag
    if _rag is None:
        from services.retrieval.production_rag import ProductionRAG
        _rag = ProductionRAG()
    return _rag


def get_session_manager():
    global _session_manager
    if _session_manager is None:
        from db.redisclient import SessionManager
        _session_manager = SessionManager()
    return _session_manager


class ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    query_type: str
    scope: str
    citations: list
    discovery: dict
    warnings: list
    paper_registry: list


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    sm = get_session_manager()
    rag = get_rag()

    # Get or create session
    session_id = request.session_id or sm.create_session()

    # Load conversation context from Redis
    session_context = sm.get_context(session_id, last_n=5)

    # Run full RAG pipeline
    try:
        result = rag.answer_question(
            question=request.query,
            session_id=session_id,
            session_context=session_context
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG pipeline failed: {str(e)}")

    # Save turn to Redis
    orch = result.get("orchestrator", {})
    rag_result = result.get("rag", {})

    sm.add_turn(
        session_id=session_id,
        query=request.query,
        answer=rag_result.get("answer", ""),
        papers_used=[p["paper_id"] for p in orch.get("paper_registry", [])],
        query_type=orch.get("query_type", "simple")
    )

    return ChatResponse(
        session_id=session_id,
        answer=rag_result.get("answer", ""),
        query_type=orch.get("query_type", "simple"),
        scope=orch.get("scope", "general"),
        citations=rag_result.get("citations", []),
        discovery=result.get("discovery", {}),
        warnings=orch.get("warnings", []),
        paper_registry=orch.get("paper_registry", [])
    )