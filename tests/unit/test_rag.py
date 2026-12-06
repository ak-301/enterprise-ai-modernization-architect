"""Unit tests for Stage 6 chunking, stub embeddings, and citation rules."""

from __future__ import annotations

from app.rag.chunking import chunk_acme_documents
from app.rag.cite import extract_claimed_evidence_ids, grounded_answer_stub, validate_citations
from app.rag.embeddings import StubEmbeddingProvider, cosine_similarity
from app.rag.pipeline import build_in_memory_acme_index, rag_demo, retrieve_acme


def test_chunk_acme_documents_have_evidence_ids() -> None:
    drafts = chunk_acme_documents()
    assert len(drafts) >= 6
    ids = {d.document_external_id for d in drafts}
    assert "DOC-MIG-008" in ids
    assert "DOC-SEC-014" in ids
    assert all("#" in d.evidence_id for d in drafts)
    assert all(d.content.strip() for d in drafts)


def test_stub_embeddings_are_deterministic_and_normalized() -> None:
    embedder = StubEmbeddingProvider(dimensions=384)
    a = embedder.embed_query("migration wave policy")
    b = embedder.embed_query("migration wave policy")
    c = embedder.embed_query("totally unrelated zzqx")
    assert a == b
    assert len(a) == 384
    assert abs(sum(x * x for x in a) - 1.0) < 1e-6
    assert cosine_similarity(a, b) > 0.99
    assert cosine_similarity(a, c) < cosine_similarity(a, b)


def test_retrieve_migration_policy_in_memory() -> None:
    result = retrieve_acme("Which systems can enter Wave 1 migration?", session=None, top_k=3)
    assert result.insufficient_evidence is False
    joined = " ".join(h.content.lower() for h in result.hits)
    assert "wave" in joined or "migration" in joined
    assert any(h.document_external_id == "DOC-MIG-008" for h in result.hits)


def test_retrieve_security_policy_in_memory() -> None:
    result = retrieve_acme("encryption requirements for payment card data", session=None)
    assert result.hits
    assert any(h.document_external_id == "DOC-SEC-014" for h in result.hits)


def test_insufficient_evidence_when_no_hits() -> None:
    drafts, vectors = build_in_memory_acme_index()
    from app.rag.retrieve import retrieve_in_memory

    result = retrieve_in_memory(
        "zzqxnonexistenttoken12345",
        drafts,
        vectors,
        top_k=3,
        min_score=0.99,
    )
    answer = grounded_answer_stub(result)
    assert answer["status"] == "insufficient_evidence"
    assert answer["answer"] == "Insufficient evidence."


def test_validate_citations_rejects_invented_ids() -> None:
    allowed = {"DOC-MIG-008#1", "DOC-SEC-014#2"}
    claimed = extract_claimed_evidence_ids("See DOC-MIG-008#1 and DOC-FAKE-999#1")
    valid, invented = validate_citations(claimed, allowed_ids=allowed)
    assert "DOC-MIG-008#1" in valid
    assert "DOC-FAKE-999#1" in invented


def test_rag_demo_in_memory() -> None:
    payload = rag_demo("Azure Container Apps landing zone")
    assert "retrieval" in payload
    assert payload["citation_check"]["invented"] == []
