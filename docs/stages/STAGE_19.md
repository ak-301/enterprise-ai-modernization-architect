# Stage 19 — Azure Deployment Architecture

## 1. Status

**COMPLETED** (architecture documentation only — **not deployed**)

## 2. What are we building?

A clear mapping from the local Docker stack to Azure services — without claiming a live cloud deployment.

## 6–7. Mapping

```
Local Docker Compose API  →  Azure Container Apps / App Service
Local PostgreSQL+pgvector →  Azure Database for PostgreSQL Flexible Server (+ pgvector)
Local filesystem docs     →  Azure Blob Storage
Stub / local embeddings   →  Azure OpenAI (chat + embeddings)
structlog JSON logs       →  Azure Monitor / Application Insights
```

Same `AIMA_*` switches: `AIMA_STORAGE_BACKEND`, `AIMA_LLM_PROVIDER`, `AIMA_OTEL_ENABLED`.

## 8. Implementation

Documentation + settings hooks only. **No Terraform / Bicep / live Azure resources** in this portfolio pass.

## 22. Stage summary

- Status: **COMPLETED** (docs)
- Deploy status: **NOT DEPLOYED**
