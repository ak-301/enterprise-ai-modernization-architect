"""Chunk synthetic architecture/policy markdown into citeable pieces."""

from __future__ import annotations

import re
from pathlib import Path

from app.rag.models import ChunkDraft
from app.synthetic.acme import ACME_DOCS_DIR, REPO_ROOT, list_architecture_documents

_HEADING_RE = re.compile(r"^#\s+(DOC-[A-Z]+-\d+)\s*[—\-:]?\s*(.*)$")
_DOC_ID_FROM_NAME = re.compile(r"^(DOC-[A-Z]+-\d+)")
_SYNTHETIC_BANNERS = {
    "SYNTHETIC DOCUMENT",
    "SYNTHETIC DOCUMENT — ACME FINANCIAL SERVICES",
}


def _approx_token_count(text: str) -> int:
    """Rough token estimate (words) — enough for inventory metadata."""
    return max(1, len(text.split()))


def _infer_doc_type(doc_id: str) -> str:
    prefix = doc_id.split("-")[1] if "-" in doc_id else "GEN"
    mapping = {
        "ARCH": "architecture",
        "MIG": "migration_policy",
        "SEC": "security_policy",
        "CLOUD": "cloud_standard",
        "DR": "disaster_recovery",
        "OPS": "runbook",
    }
    return mapping.get(prefix, "policy")


def _parse_title_and_id(path: Path, text: str) -> tuple[str, str]:
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    match = _HEADING_RE.match(first)
    if match:
        return match.group(1), (match.group(2).strip() or match.group(1))
    name_match = _DOC_ID_FROM_NAME.match(path.stem)
    doc_id = name_match.group(1) if name_match else path.stem
    return doc_id, first.lstrip("# ").strip() or doc_id


def _split_paragraphs(body: str) -> list[str]:
    parts = re.split(r"\n\s*\n", body.strip())
    chunks: list[str] = []
    for part in parts:
        cleaned = part.strip()
        if not cleaned:
            continue
        # Drop standalone synthetic banners; keep contentful paragraphs.
        upper = cleaned.upper()
        if upper in _SYNTHETIC_BANNERS:
            continue
        if upper.startswith("SYNTHETIC DOCUMENT") and len(cleaned) < 80:
            continue
        chunks.append(cleaned)
    return chunks


def chunk_markdown_document(path: Path) -> list[ChunkDraft]:
    """Split one markdown file into paragraph chunks with evidence IDs."""
    text = path.read_text(encoding="utf-8")
    doc_id, title = _parse_title_and_id(path, text)
    lines = text.splitlines()
    body = "\n".join(lines[1:]) if lines and lines[0].lstrip().startswith("#") else text
    paragraphs = _split_paragraphs(body)
    if not paragraphs:
        paragraphs = [text.strip()]

    drafts: list[ChunkDraft] = []
    for index, content in enumerate(paragraphs):
        evidence_id = f"{doc_id}#{index + 1}"
        drafts.append(
            ChunkDraft(
                document_external_id=doc_id,
                evidence_id=evidence_id,
                chunk_index=index,
                content=content,
                title=title,
                doc_type=_infer_doc_type(doc_id),
                source_path=str(path.resolve().relative_to(REPO_ROOT)),
                token_count=_approx_token_count(content),
                metadata={"filename": path.name},
            )
        )
    return drafts


def chunk_acme_documents(docs_dir: Path | None = None) -> list[ChunkDraft]:
    """Chunk all Acme DOC-*.md files under data/documents/acme."""
    root = docs_dir or ACME_DOCS_DIR
    paths = (
        sorted(root.glob("DOC-*.md"))
        if docs_dir is not None
        else list_architecture_documents()
    )
    drafts: list[ChunkDraft] = []
    for path in paths:
        drafts.extend(chunk_markdown_document(path))
    return drafts
