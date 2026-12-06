"""Stage 6 orchestration: chunk → embed → store → retrieve → cite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config.settings import Settings, get_settings
from app.rag.chunking import chunk_acme_documents
from app.rag.cite import grounded_answer_stub, validate_citations
from app.rag.embeddings import get_embedding_provider
from app.rag.models import ChunkDraft, IngestResult, RetrievalResult
from app.rag.retrieve import retrieve_from_db, retrieve_in_memory
from app.rag.store import ingest_acme_knowledge_base
from app.synthetic.acme import REPO_ROOT

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_RAG_REPORT_PATH = PROCESSED_DIR / "rag_index_summary.json"


def write_rag_summary(payload: dict[str, Any], path: Path = DEFAULT_RAG_REPORT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def build_in_memory_acme_index(
    settings: Settings | None = None,
) -> tuple[list[ChunkDraft], list[list[float]]]:
    """Chunk + embed Acme docs without Postgres (for unit tests / dry demos)."""
    cfg = settings or get_settings()
    drafts = chunk_acme_documents()
    vectors = get_embedding_provider(cfg).embed_texts([d.content for d in drafts])
    return drafts, vectors


def ingest_and_summarize(
    session: Session,
    *,
    project_external_id: str = "PROJ-ACME-001",
    write_report: bool = True,
    report_path: Path | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    result = ingest_acme_knowledge_base(
        session,
        project_external_id=project_external_id,
        settings=settings,
    )
    if write_report:
        write_rag_summary(
            {
                **result.to_dict(),
                "embedding_provider": (settings or get_settings()).llm_provider,
                "embedding_dimensions": (settings or get_settings()).embedding_dimensions,
            },
            path=report_path or DEFAULT_RAG_REPORT_PATH,
        )
    return result


def retrieve_acme(
    query: str,
    *,
    session: Session | None = None,
    project_external_id: str = "PROJ-ACME-001",
    top_k: int = 3,
    settings: Settings | None = None,
) -> RetrievalResult:
    """Retrieve from DB when session provided; otherwise in-memory Acme index."""
    if session is not None:
        return retrieve_from_db(
            session,
            query,
            project_external_id=project_external_id,
            top_k=top_k,
            settings=settings,
        )
    drafts, vectors = build_in_memory_acme_index(settings=settings)
    return retrieve_in_memory(
        query,
        drafts,
        vectors,
        top_k=top_k,
        settings=settings,
    )


def rag_demo(query: str, session: Session | None = None) -> dict[str, Any]:
    """Retrieve + grounded stub answer for CLI demos."""
    result = retrieve_acme(query, session=session)
    answer = grounded_answer_stub(result)
    valid, invented = validate_citations(
        list(answer.get("evidence_ids", [])),  # type: ignore[arg-type]
        allowed_ids=set(result.evidence_ids),
    )
    return {
        "retrieval": result.to_dict(),
        "answer": answer,
        "citation_check": {"valid": valid, "invented": invented},
    }
