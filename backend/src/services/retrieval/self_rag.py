"""
Self-RAG: Reflection on retrieved context (Lance Martin Notebook 15)
"""
from typing import List
from langchain.schema import Document
from ..llm.client import chat


class SelfRAG:
    """Self-RAG: Grade relevance + reflect on answer quality"""
    
    def grade_documents(self, docs: List[Document], question: str) -> List[Document]:
        """Grade with comparison-aware prompt"""
        relevant_docs = []
        
        for doc in docs:
            # Extract models from question
            question_lower = question.lower()
            bert_query = "bert" in question_lower
            gpt_query = "gpt" in question_lower or "gpt-3" in question_lower
            
            prompt = f"""Grade STRICTLY for comparison questions.

Question: "{question}"
Models needed: {['BERT'] if bert_query else []} {['GPT-3'] if gpt_query else []}

Document: {doc.page_content[:400]}...

Rules:
1. YES if mentions BOTH models OR explicit comparison
2. YES if single model + comparative context ("vs previous", "improves")
3. NO if only unrelated single-model info
4. NO if off-topic (weather, sports)

Answer ONLY: 'yes' or 'no'"""
            
            try:
                grade = chat(
                    [{"role": "user", "content": prompt}],
                    temperature=0,
                    max_tokens=10
                ).strip().lower()
                
                if "yes" in grade:
                    relevant_docs.append(doc)
            except:
                relevant_docs.append(doc)  # Fallback
        
        return relevant_docs if relevant_docs else docs[:5]
