"""Typed structures for Stage 6 knowledge base / RAG."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChunkDraft:
    """A citeable document slice before persistence."""

    document_external_id: str
    evidence_id: str
    chunk_index: int
    content: str
    title: str
    doc_type: str
    source_path: str
    token_count: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalHit:
    evidence_id: str
    document_external_id: str
    content: str
    score: float
    chunk_index: int
    title: str | None = None


@dataclass
class RetrievalResult:
    query: str
    hits: list[RetrievalHit]
    insufficient_evidence: bool

    @property
    def evidence_ids(self) -> list[str]:
        return [h.evidence_id for h in self.hits]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "insufficient_evidence": self.insufficient_evidence,
            "evidence_ids": self.evidence_ids,
            "hits": [asdict(h) for h in self.hits],
        }


@dataclass
class IngestResult:
    project_external_id: str
    documents_stored: int
    chunks_stored: int
    evidence_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
