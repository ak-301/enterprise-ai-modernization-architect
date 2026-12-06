# Stage 06 — Knowledge Base & RAG

## 1. Status

**COMPLETED**

Verified with unit + integration tests. Full suite: **59 pytest tests passed** when Stage 6 landed. Stub embeddings by default; OpenAI-compatible provider wired via settings.

## 2. What are we building?

Ingest Acme architecture/policy docs → chunk with **evidence IDs** → embed → store → retrieve top-k → cite (or say **Insufficient evidence**).

## 3. Why are we building it?

Policies and runbooks are unstructured; answers must be grounded in citeable sources.

## 4. What problem does it solve?

Ungrounded LLM answers about migration policy (invented `DOC-…` IDs).

## 5. Concepts I need to understand first

### Embedding

**Simple:** Text → list of numbers capturing meaning.  
**How here:** Default **stub** hashed bag-of-tokens (deterministic, no API key). Optional OpenAI-compatible `/embeddings` when `AIMA_LLM_PROVIDER` ≠ `stub`.

### Chunk + Evidence ID

**Simple:** Paragraph slice with a stable ID like `DOC-MIG-008#1`.  
**Why:** Citations must map to real stored chunks.

### Retrieval

**Simple:** Cosine similarity over stored embeddings; return top-k.  
**Failure:** Empty hits → `Insufficient evidence.`

### RAG

**Simple:** Retrieve first, then (optionally) generate using those pieces.  
**Stage 6 honesty:** Generation is a **stub synthesis** of retrieved snippets — full LLM answering lands with the agent (Stage 11).

## 6. Technologies used

### PostgreSQL embeddings

- **What:** Float vectors stored on `document_chunks.embedding` (JSONB)  
- **Why:** Works on any local Postgres; Compose still ships `pgvector/pgvector:pg16` for a later native vector index  
- **How:** Alembic revision `a1b2c3d4e5f6`

### Stub / OpenAI-compatible embeddings

- **What:** `StubEmbeddingProvider` or HTTP `/embeddings`  
- **Why:** Tests and demos without paid keys; cloud path stays config-switched  

## 7. Architecture

```
data/documents/acme/DOC-*.md
        ↓ chunk (evidence_id = DOC-…#n)
        ↓ embed (stub | openai_compatible | azure_openai)
        ↓ store Document + DocumentChunk (+ embedding JSONB)
        ↓ retrieve top-k by cosine similarity
        ↓ validate citations / insufficient evidence
```

CLI:

```bash
python -m app.rag ingest
python -m app.rag query "Which systems can enter Wave 1?"
python -m app.rag query "encryption for payment card data" --from-db
```

## 8. Implementation

Shipped:

1. `app/rag/` — chunking, embeddings, store, retrieve, cite, pipeline, CLI  
2. Alembic migration adding `document_chunks.embedding`  
3. Settings: `embedding_dimensions` (default 384)  
4. In-memory retrieval for unit tests; Postgres path for integration  
5. Citation validator rejects invented evidence IDs  
6. Grounded stub answer envelope (`ok` | `insufficient_evidence`)

**Not shipped:** Live LLM generation of prose answers; native pgvector `<=>` ANN index; Streamlit UI.

## 9. Files

| Path | Responsibility |
|------|----------------|
| `app/rag/chunking.py` | Markdown → chunks + evidence IDs |
| `app/rag/embeddings.py` | Stub + OpenAI-compatible providers |
| `app/rag/store.py` | Persist docs/chunks |
| `app/rag/retrieve.py` | Cosine top-k retrieval |
| `app/rag/cite.py` | Citation validation + stub answer |
| `app/rag/pipeline.py` | Orchestration |
| `alembic/versions/a1b2c3d4e5f6_*.py` | Embedding column |
| `tests/unit/test_rag.py` | Chunk/embed/retrieve/cite |
| `tests/integration/test_rag_store.py` | DB ingest + retrieve |

## 10. Example

```python
from app.rag import retrieve_acme, grounded_answer_stub

result = retrieve_acme("unsupported VB6 runtimes before migration")
print(result.evidence_ids)  # e.g. DOC-MIG-008#…
print(grounded_answer_stub(result)["status"])  # ok
```

## 11. Failure scenarios

- No matching chunks → Insufficient evidence  
- Invented citation IDs → rejected by `validate_citations`  
- Missing project on DB ingest → project auto-created for RAG demos  
- Live embedding API down → use stub provider for local work

## 12. How we handle failures

Prefer abstention over hallucination. Never invent evidence IDs. Stub generation only restates retrieved snippets.

## 13. Important engineering decisions

- Evidence IDs are `#`-suffixed chunk labels under the document DOC-ID  
- Default provider is **stub** (honest, testable)  
- Embeddings as JSONB for portability; Docker pgvector image remains for future ANN  
- LLM chat generation deferred to Stage 11 agent

## 14. Alternatives

| Alternative | Why rejected (for now) |
|-------------|------------------------|
| Dump whole docs into the LLM | No citations; expensive; hallucinates |
| Require pgvector extension day one | Breaks local non-extension Postgres tests |
| Skip RAG | Agent would invent policy |

## 15. What I learned

Grounding is a product feature: chunk IDs, retrieval thresholds, and “Insufficient evidence” matter more than flashy generation.

## 16. Interview questions

1. What does Stage 6 produce?  
2. Why evidence IDs?  
3. What happens when retrieval returns nothing?  
4. Stub vs real embeddings?  
5. How do you stop invented citations?  
6. When add native pgvector indexes?

## 17. Interview answers

1. “Chunked, embedded, citeable policy knowledge with retrieval.”  
2. “So recommendations can point at real sources.”  
3. “We say Insufficient evidence — we don’t invent policy.”  
4. “Stub is deterministic for tests; OpenAI-compatible/Azure when configured.”  
5. “Validate claimed IDs against retrieved/known set.”  
6. “When measured latency/scale needs ANN — Compose image is already pgvector-capable.”

## 18. 30-second explanation

“Stage 6 turns Acme architecture and policy markdown into citeable chunks with evidence IDs, embeds them, stores them in Postgres, and retrieves top matches for a question. If nothing relevant is found, we say Insufficient evidence instead of guessing.”

## 19. 2-minute explanation

“Unstructured migration and security policies can’t live only in an LLM’s head. We chunk the synthetic Acme docs, assign IDs like DOC-MIG-008#1, embed with a stub model locally (or an OpenAI-compatible API when configured), store vectors on document_chunks, and retrieve by cosine similarity. Citation validation rejects invented DOC IDs. Generation in this stage is a stub that restates retrieved snippets — the controlled agent later will call this retrieval tool before recommending.”

## 20. Deep-dive questions

- How do you evaluate retrieval quality?  
- What is the rollback if a bad doc is ingested?  
- How does this interact with human approval?

## 21. Production version

Real embedding models, native pgvector indexes, PII redaction, auth on project scope, retrieval eval harness (Stage 14), token/cost metrics (Stage 16).

## 22. Stage summary

- Status: **COMPLETED**  
- Goal: ingest → chunk → embed → retrieve → cite  
- Key tech: embeddings (stub/API), Postgres, evidence IDs  
- Next: Stage 9 Cost Engine (Stages 7–8 COMPLETED)
