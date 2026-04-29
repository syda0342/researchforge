import redis
import json
import uuid
from datetime import timedelta

r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)


class SessionManager:

    def create_session(self, title: str = "New Research") -> str:
        session_id = str(uuid.uuid4())
        r.setex(f"session:{session_id}", timedelta(hours=24), json.dumps({
            "title": title,
            "queries": [],
            "inferred_goal": None,
            "papers_referenced": [],
            "created": "2026-03-28"
        }))
        return session_id

    def get_session(self, session_id: str) -> dict:
        data = r.get(f"session:{session_id}")
        if data:
            session = json.loads(data)
            if "queries" not in session:
                session["queries"] = []
            return session
        return {
            "title": "New Research",
            "queries": [],
            "inferred_goal": None,
            "papers_referenced": []
        }

    def add_query(self, session_id: str, query_data: dict):
        session = self.get_session(session_id)
        session["queries"].append(query_data)
        if len(session["queries"]) > 50:
            session["queries"] = session["queries"][-50:]
        r.setex(f"session:{session_id}", timedelta(hours=24), json.dumps(session))
        return self.get_session(session_id)

    def get_context(self, session_id: str, last_n: int = 5) -> dict:
        session = self.get_session(session_id)
        queries = session.get("queries", [])
        return {
            "turns": queries[-last_n:],
            "inferred_goal": session.get("inferred_goal", None),
            "papers_referenced": session.get("papers_referenced", []),
            "total_queries": len(queries)
        }

    def add_turn(self, session_id: str, query: str, answer: str,
                 papers_used: list, query_type: str):
        turn = {
            "query": query,
            "answer": answer[:300],
            "papers_used": papers_used,
            "query_type": query_type
        }
        session = self.get_session(session_id)
        session["queries"].append(turn)
        if len(session["queries"]) > 50:
            session["queries"] = session["queries"][-50:]

        # Track papers referenced in this session
        existing = session.get("papers_referenced", [])
        for pid in papers_used:
            if pid and pid not in existing:
                existing.append(pid)
        session["papers_referenced"] = existing

        r.setex(f"session:{session_id}", timedelta(hours=24), json.dumps(session))

    def update_goal(self, session_id: str, goal: str):
        session = self.get_session(session_id)
        session["inferred_goal"] = goal
        r.setex(f"session:{session_id}", timedelta(hours=24), json.dumps(session))