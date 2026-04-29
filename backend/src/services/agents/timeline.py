"""
Timeline Agent: Session Timeline Management
"""
import uuid
from typing import Dict
from langsmith import traceable


class TimelineAgent:
    """Session Timeline Management"""
    
    def __init__(self):
        self.run_id = str(uuid.uuid4())
        try:
            from db.redis_client import SessionManager
            self.timeline = SessionManager()
        except:
            self.timeline = None
            print("⚠️ Redis not available, timeline disabled")
    
    @traceable(
        name="Timeline Record",
        run_type="tool",
        tags=["agent", "timeline"],
        metadata={"agent": "timeline"}
    )
    def record_query(self, session_id: str, query_data: dict) -> dict:
        """Record query with tracing"""
        if self.timeline:
            return self.timeline.add_query(session_id, query_data)
        return {}
    
    @traceable(
        name="Timeline Retrieval",
        run_type="retriever",
        tags=["agent", "timeline"],
        metadata={"agent": "timeline"}
    )
    def get_timeline(self, session_id: str) -> dict:
        """Get timeline with insights"""
        if not self.timeline:
            return {"query_history": [], "total_queries": 0, "insights": []}
        
        session = self.timeline.get_session(session_id)
        history = session.get("queries", [])
        return {
            "query_history": history[-5:],
            "total_queries": len(history),
            "insights": self._generate_insights(history)
        }
    
    def _generate_insights(self, history):
        types = [q.get("type", "unknown") for q in history]
        if types.count("comparison") >= 2:
            return ["🔍 Comparison research pattern detected"]
        return ["Exploring research questions"]
