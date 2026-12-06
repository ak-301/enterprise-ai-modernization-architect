# Demo Script — Enterprise AI Modernization Architect

**Audience:** interview / hiring manager walkthrough (~10–15 minutes)  
**Data:** SIMULATED Acme Financial Services only  
**Costs:** ASSUMED model — not Azure invoices  
**Eval:** report only MEASURED scenario counts

## Prerequisites

```bash
docker compose -f docker/docker-compose.yml up -d
cp .env.example .env   # if needed
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

Optional UI:

```bash
pip install -e ".[ui]"
streamlit run ui/streamlit/app.py
```

## Path

1. **Ingest** — `python -m app.ingestion` (quality gates + Postgres load)
2. **Graph** — `python -m app.graph` (hubs, cycles, bottlenecks)
3. **RAG** — `python -m app.rag query "sensitive data encryption"`
4. **Analyze** — `python -m app.analysis` (6R + Replace candidates)
5. **Risk** — `python -m app.risk`
6. **Cost** — `python -m app.cost` (show ASSUMED disclaimer)
7. **Waves** — `python -m app.migration` (Payment often Wave 0 prep; mainframe Wave 4)
8. **Agent** — `python -m app.agents --application-id APP-PAY-001`
9. **API** — `GET /api/v1/projects/PROJ-ACME-001/waves` then recommend/approve with `X-Role: architect`
10. **Eval** — `python -m app.evaluation` (measured pass/fail only)

## Talking points

- Deterministic engines own math; agent synthesizes with citations.
- Critical apps → `pending_approval` (policy-as-code).
- Never invent `DOC-…` evidence IDs.
- Limitations: synthetic data, stub LLM default, Azure not deployed.
