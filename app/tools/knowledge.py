"""Knowledge-base retrieval tool (Stage 6 wrapper)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.rag.pipeline import retrieve_acme
from app.tools.portfolio import DEFAULT_PROJECT_ID, source_label


def retrieve_architecture_docs(
    query: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
    top_k: int = 3,
) -> dict[str, Any]:
    """Retrieve citeable architecture/policy chunks; evidence IDs come only from hits."""
    result = retrieve_acme(
        query,
        session=session,
        project_external_id=project_id,
        top_k=top_k,
    )
    payload = result.to_dict()
    payload["found"] = not result.insufficient_evidence
    payload["source"] = source_label(session)
    return payload
