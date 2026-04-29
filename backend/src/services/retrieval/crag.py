"""
CRAG: Corrective RAG with web fallback
Uses Tavily for real-time web search when local docs are insufficient
"""
import os
import re
from typing import List
from langchain.schema import Document
from dotenv import load_dotenv
load_dotenv()


class CRAG:
    def __init__(self):
        self.tavily_key = os.getenv("TAVILY_API_KEY")
        self.tavily_client = None

        print(f"  🔍 DEBUG: Tavily key loaded? {bool(self.tavily_key)}")

        if self.tavily_key:
            try:
                from tavily import TavilyClient
                self.tavily_client = TavilyClient(api_key=self.tavily_key)
                print("  ✅ Tavily initialized for CRAG web fallback")
            except Exception as e:
                print(f"  ⚠️ Tavily init failed: {e}")
        else:
            print("  ⚠️ TAVILY_API_KEY not set, web fallback disabled")

    def check_relevance(self, docs: List[Document], question: str,
                        use_web: bool = False, is_followup: bool = False) -> bool:
        """
        Returns True = docs are relevant (don't trigger web).
        Returns False = trigger web fallback.
        """
        # INTENT GATE — before any keyword matching
        if not use_web:
            print("  ✅ CRAG: Skipping — orchestrator said use_web=False")
            return True
        if is_followup:
            print("  ✅ CRAG: Skipping — follow-up query")
            return True

        if not docs:
            print("  ⚠️ CRAG: No documents to check")
            return False

        STOPWORDS = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has',
            'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may',
            'might', 'can', 'vs', 'versus', 'compare', 'what', 'how', 'why', 'when',
            'use', 'uses', 'used', 'this', 'that', 'these', 'those', 'with', 'from'
        }

        # Strip punctuation then extract terms
        raw_terms = re.sub(r'[^\w\s]', ' ', question.lower()).split()
        question_terms = {t for t in raw_terms if t not in STOPWORDS and len(t) >= 3}

        if not question_terms:
            print("  ⚠️ CRAG: No meaningful terms in question")
            return True

        print(f"  🔍 CRAG: Key terms: {list(question_terms)[:5]}")

        relevant_count = 0
        for i, doc in enumerate(docs[:5]):
            doc_clean = re.sub(r'[^\w\s]', ' ', doc.page_content.lower())
            doc_terms = set(doc_clean.split()) - STOPWORDS

            matches = question_terms & doc_terms
            match_ratio = len(matches) / len(question_terms) if question_terms else 0
            is_doc_relevant = match_ratio >= 0.3

            if not is_doc_relevant:
                for term in question_terms:
                    if doc.page_content.lower().count(term) >= 2:
                        is_doc_relevant = True
                        break

            if is_doc_relevant:
                relevant_count += 1
                print(f"  ✓ Doc {i+1}: Relevant (matches: {matches})")
            else:
                print(f"  ✗ Doc {i+1}: Not relevant")

        is_relevant = relevant_count >= 2
        if not is_relevant:
            print(f"  ⚠️ CRAG: Low relevance ({relevant_count}/5), triggering web fallback")
        else:
            print(f"  ✅ CRAG: Good relevance ({relevant_count}/5), using local docs")

        return is_relevant

    def fallback_retrieve(self, question: str, max_results: int = 5) -> List[Document]:
        """Web search fallback using Tavily"""
        if not self.tavily_client:
            print("  ⚠️ CRAG: Tavily not configured, skipping web fallback")
            return []

        try:
            print(f"  🌐 CRAG: Searching web for: '{question}'")
            response = self.tavily_client.search(
                query=question,
                search_depth="advanced",
                max_results=max_results,
                include_answer=False,
                include_raw_content=True
            )

            web_docs = []
            for result in response.get('results', []):
                doc = Document(
                    page_content=result.get('content', ''),
                    metadata={
                        'source': 'web',
                        'url': result.get('url', ''),
                        'title': result.get('title', ''),
                        'score': result.get('score', 0.0),
                        'crag_fallback': True
                    }
                )
                web_docs.append(doc)

            print(f"  ✅ CRAG: Retrieved {len(web_docs)} web results")
            return web_docs

        except Exception as e:
            print(f"  ❌ CRAG web fallback failed: {e}")
            return []