"""Citation validation — never invent evidence IDs."""

from __future__ import annotations

import re

from app.rag.models import RetrievalResult

_EVIDENCE_RE = re.compile(r"DOC-[A-Z]+-\d+(?:#\d+)?")


def extract_claimed_evidence_ids(text: str) -> list[str]:
    return _EVIDENCE_RE.findall(text)


def validate_citations(
    claimed_ids: list[str],
    *,
    allowed_ids: set[str],
) -> tuple[list[str], list[str]]:
    """Return (valid, invented) evidence IDs."""
    valid: list[str] = []
    invented: list[str] = []
    for evidence_id in claimed_ids:
        if evidence_id in allowed_ids:
            valid.append(evidence_id)
        else:
            invented.append(evidence_id)
    return valid, invented


def grounded_answer_stub(result: RetrievalResult) -> dict[str, object]:
    """Build a grounded answer envelope without calling an LLM.

    Stage 6 focuses on retrieve + cite. Generation stays optional/stubbed:
    if nothing retrieved → Insufficient evidence.
    """
    if result.insufficient_evidence or not result.hits:
        return {
            "status": "insufficient_evidence",
            "answer": "Insufficient evidence.",
            "evidence_ids": [],
            "query": result.query,
        }
    snippets = []
    for hit in result.hits:
        snippets.append(f"[{hit.evidence_id}] {hit.content[:240]}")
    return {
        "status": "ok",
        "answer": "Retrieved policy evidence (stub synthesis — no LLM generation):\n"
        + "\n".join(snippets),
        "evidence_ids": result.evidence_ids,
        "query": result.query,
    }
