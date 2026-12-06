"""Integration tests: Stage 6 RAG ingest + pgvector retrieval."""

from __future__ import annotations

from app.models import Document, DocumentChunk
from app.rag.cite import grounded_answer_stub
from app.rag.pipeline import ingest_and_summarize
from app.rag.retrieve import retrieve_from_db
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_ingest_acme_docs_and_retrieve(db_session: Session) -> None:
    result = ingest_and_summarize(db_session, write_report=False)
    assert result.documents_stored >= 6
    assert result.chunks_stored >= 6
    assert any(eid.startswith("DOC-MIG-008#") for eid in result.evidence_ids)

    doc_count = db_session.scalar(select(func.count()).select_from(Document))
    chunk_count = db_session.scalar(select(func.count()).select_from(DocumentChunk))
    assert doc_count == result.documents_stored
    assert chunk_count == result.chunks_stored

    embedded = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.embedding.is_not(None))
    )
    assert embedded == result.chunks_stored

    retrieval = retrieve_from_db(
        db_session,
        "unsupported runtimes like VB6 before migration",
        top_k=3,
    )
    assert retrieval.insufficient_evidence is False
    assert any(h.document_external_id == "DOC-MIG-008" for h in retrieval.hits)

    answer = grounded_answer_stub(retrieval)
    assert answer["status"] == "ok"
    assert answer["evidence_ids"]
