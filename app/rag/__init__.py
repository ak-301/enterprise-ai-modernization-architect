"""Stage 6 — Knowledge Base & RAG."""

from app.rag.cite import grounded_answer_stub, validate_citations
from app.rag.models import ChunkDraft, IngestResult, RetrievalHit, RetrievalResult
from app.rag.pipeline import ingest_and_summarize, rag_demo, retrieve_acme

__all__ = [
    "ChunkDraft",
    "IngestResult",
    "RetrievalHit",
    "RetrievalResult",
    "grounded_answer_stub",
    "ingest_and_summarize",
    "rag_demo",
    "retrieve_acme",
    "validate_citations",
]
