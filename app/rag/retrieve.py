"""Retrieve citeable chunks via cosine similarity over stored embeddings."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import Settings, get_settings
from app.models import Document, DocumentChunk, Project
from app.rag.embeddings import EmbeddingProvider, cosine_similarity, get_embedding_provider
from app.rag.models import ChunkDraft, RetrievalHit, RetrievalResult


def retrieve_in_memory(
    query: str,
    drafts: list[ChunkDraft],
    embeddings: list[list[float]],
    *,
    top_k: int = 3,
    min_score: float = 0.05,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> RetrievalResult:
    """Cosine retrieval over precomputed chunk embeddings (unit-test friendly)."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    if len(drafts) != len(embeddings):
        raise ValueError("drafts and embeddings length mismatch")
    q = provider.embed_query(query)
    scored: list[tuple[float, ChunkDraft]] = []
    for draft, emb in zip(drafts, embeddings, strict=True):
        score = cosine_similarity(q, emb)
        if score >= min_score:
            scored.append((score, draft))
    scored.sort(key=lambda item: item[0], reverse=True)
    hits = [
        RetrievalHit(
            evidence_id=draft.evidence_id,
            document_external_id=draft.document_external_id,
            content=draft.content,
            score=score,
            chunk_index=draft.chunk_index,
            title=draft.title,
        )
        for score, draft in scored[:top_k]
    ]
    return RetrievalResult(
        query=query,
        hits=hits,
        insufficient_evidence=len(hits) == 0,
    )


def retrieve_from_db(
    session: Session,
    query: str,
    *,
    project_external_id: str = "PROJ-ACME-001",
    top_k: int = 3,
    min_score: float = 0.05,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> RetrievalResult:
    """Retrieve top-k chunks for a project using stored JSONB embeddings."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        return RetrievalResult(query=query, hits=[], insufficient_evidence=True)

    rows = session.execute(
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.project_id == project.id)
        .where(DocumentChunk.embedding.is_not(None))
    ).all()

    qvec = provider.embed_query(query)
    scored: list[tuple[float, DocumentChunk, Document]] = []
    for chunk, document in rows:
        emb = chunk.embedding
        if not isinstance(emb, list) or not emb:
            continue
        score = cosine_similarity(qvec, [float(x) for x in emb])
        if score >= min_score:
            scored.append((score, chunk, document))
    scored.sort(key=lambda item: item[0], reverse=True)

    hits = [
        RetrievalHit(
            evidence_id=chunk.evidence_id,
            document_external_id=document.external_id,
            content=chunk.content,
            score=score,
            chunk_index=chunk.chunk_index,
            title=document.title,
        )
        for score, chunk, document in scored[:top_k]
    ]
    return RetrievalResult(
        query=query,
        hits=hits,
        insufficient_evidence=len(hits) == 0,
    )


def list_known_evidence_ids(session: Session, project_external_id: str) -> set[str]:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        return set()
    rows = session.scalars(
        select(DocumentChunk.evidence_id)
        .join(Document)
        .where(Document.project_id == project.id)
    ).all()
    return set(rows)
