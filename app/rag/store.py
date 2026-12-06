"""Persist documents and embedded chunks into PostgreSQL + pgvector."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config.settings import Settings, get_settings
from app.models import Document, DocumentChunk, Project
from app.rag.chunking import chunk_acme_documents
from app.rag.embeddings import EmbeddingProvider, get_embedding_provider
from app.rag.models import ChunkDraft, IngestResult


def _ensure_project(session: Session, project_external_id: str) -> Project:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is not None:
        return project
    project = Project(
        external_id=project_external_id,
        name="Acme Financial Services — Knowledge Base",
        organization_name="Acme Financial Services",
        industry="financial_services",
        description="Auto-created for Stage 6 RAG ingest when Stage 4 project is absent.",
    )
    session.add(project)
    session.flush()
    return project


def store_chunks(
    session: Session,
    drafts: list[ChunkDraft],
    *,
    project_external_id: str = "PROJ-ACME-001",
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
    replace_existing: bool = True,
) -> IngestResult:
    """Embed and upsert document chunks for a project."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    project = _ensure_project(session, project_external_id)

    by_doc: dict[str, list[ChunkDraft]] = defaultdict(list)
    for draft in drafts:
        by_doc[draft.document_external_id].append(draft)

    if replace_existing:
        existing_docs = session.scalars(
            select(Document).where(Document.project_id == project.id)
        ).all()
        for doc in existing_docs:
            session.delete(doc)
        session.flush()

    vectors = provider.embed_texts([d.content for d in drafts]) if drafts else []
    evidence_ids: list[str] = []
    chunk_count = 0

    # Map draft index for embeddings
    draft_index = {id(d): i for i, d in enumerate(drafts)}

    for doc_id, doc_drafts in sorted(by_doc.items()):
        sample = doc_drafts[0]
        document = Document(
            project_id=project.id,
            external_id=doc_id,
            title=sample.title,
            doc_type=sample.doc_type,
            source_path=sample.source_path,
            version="synthetic-1",
        )
        session.add(document)
        session.flush()

        for draft in sorted(doc_drafts, key=lambda d: d.chunk_index):
            emb = vectors[draft_index[id(draft)]]
            if len(emb) != cfg.embedding_dimensions:
                raise ValueError(
                    f"Embedding dim {len(emb)} != configured {cfg.embedding_dimensions}"
                )
            session.add(
                DocumentChunk(
                    document_id=document.id,
                    evidence_id=draft.evidence_id,
                    chunk_index=draft.chunk_index,
                    content=draft.content,
                    token_count=draft.token_count,
                    embedding=emb,
                    metadata_json=draft.metadata,
                )
            )
            evidence_ids.append(draft.evidence_id)
            chunk_count += 1

    session.flush()
    return IngestResult(
        project_external_id=project_external_id,
        documents_stored=len(by_doc),
        chunks_stored=chunk_count,
        evidence_ids=sorted(evidence_ids),
    )


def ingest_acme_knowledge_base(
    session: Session,
    *,
    project_external_id: str = "PROJ-ACME-001",
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    """Chunk Acme docs, embed, and store in Postgres."""
    drafts = chunk_acme_documents()
    return store_chunks(
        session,
        drafts,
        project_external_id=project_external_id,
        embedder=embedder,
        settings=settings,
    )


def clear_project_documents(session: Session, project_external_id: str) -> None:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        return
    session.execute(delete(Document).where(Document.project_id == project.id))
    session.flush()
