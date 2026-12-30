"""RAG over data/faq.md. Returns None when the answer is not in the FAQ."""
import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

FAQ = Path(__file__).parent.parent / "data" / "faq.md"

class Answer(BaseModel):
    answerable: bool
    answer: str = ""

def facts():
    return [l[2:] for l in FAQ.read_text(encoding="utf-8").splitlines() if l.startswith("- ")]

@lru_cache
def store():
    from langchain_core.vectorstores import InMemoryVectorStore
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    emb = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    return InMemoryVectorStore.from_texts(facts(), emb)

def answer(question):
    if not os.getenv("GOOGLE_API_KEY"):  # offline: keyword match
        keys = {"visit charge": "Visit charge", "विजिट चार्ज": "Visit charge",
                "warranty": "warranty", "वारंटी": "warranty"}
        return next((f for k, v in keys.items() if k in question.lower()
                     for f in facts() if v in f), None)
    try:
        from app.llm import chat
        context = "\n".join(d.page_content for d in store().similarity_search(question, k=3))
        result = chat().with_structured_output(Answer, method="json_schema").invoke(
            "Answer ONLY from the facts. If they do not answer the exact question, set "
            "answerable to false. A visit charge is not the repair cost. Reply in the "
            f"customer's language.\nFacts:\n{context}\nQuestion: {question}")
        return result.answer if result.answerable else None
    except Exception as error:
        print(f"  [rag error] {type(error).__name__}: {error}")
        return None
