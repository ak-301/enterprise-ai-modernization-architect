# Enterprise AI Modernization Architect

Evidence-grounded platform that turns legacy portfolio data into modernization strategies, risk assessments, cost estimates, and phased cloud migration roadmaps — with human approval.

> **Honest scope:** This project uses **synthetic** enterprise data for a fictional company (Acme Financial Services). It is a decision-support portfolio project, **not** a production migration executor and **not** a claim of real Azure savings or customer deployments.

### Branding vs technical identifiers

**User-facing name:** Enterprise AI Modernization Architect (no acronym).

These **technical identifiers intentionally remain** so Stage 1–2 infrastructure does not break:

| Identifier | Why kept |
|------------|----------|
| Python package `aima` (`pyproject.toml`) | Import/install stability |
| Env prefix `AIMA_*` | Existing config contract |
| Docker names `aima-api`, `aima-db`, network/volume | Compose compatibility |
| Postgres user/db `aima` | Local DB already provisioned |
| Service name `aima-api` | Health payload / logs |

---

## Current status

| Stage | Name | Status | Label |
|-------|------|--------|-------|
| 1 | Foundation & Architecture | **Complete** | **IMPLEMENTED** |
| 2 | Enterprise Data Model | **Complete** | **IMPLEMENTED** |
| 3 | Synthetic Enterprise Environment | **Complete** | **SIMULATED** data authored |
| 4 | Data Engineering Pipeline | **Complete** | **IMPLEMENTED** |
| 5 | Dependency Graph | **Complete** | **IMPLEMENTED** |
| 6 | Knowledge Base & RAG | **Complete** | **IMPLEMENTED** |
| 7 | Modernization Analysis Engine | **Complete** | **IMPLEMENTED** |
| 8 | Risk Engine | **Complete** | **IMPLEMENTED** |
| 9 | Cost Engine | **Complete** | **IMPLEMENTED** |
| 10 | Migration Wave Planner | **Complete** | **IMPLEMENTED** |
| 11 | AI Architect Agent | **Complete** | **IMPLEMENTED** |
| 12 | Policy & Human Approval | **Complete** | **IMPLEMENTED** |
| 13 | Production API | **Complete** | **IMPLEMENTED** |
| 14 | Evaluation Framework | **Complete** | **IMPLEMENTED** |
| 15 | Failure & Resilience | **Complete** | **IMPLEMENTED** |
| 16 | Observability | **Complete** | **IMPLEMENTED** |
| 17 | Streamlit Console | **Complete** | **IMPLEMENTED** (optional `[ui]`) |
| 18 | CI/CD | **Complete** | **IMPLEMENTED** |
| 19 | Azure Architecture | **Complete** | **DOCUMENTED** (not deployed) |
| 20 | Portfolio Packaging | **Complete** | **IMPLEMENTED** |

| Category | Examples |
|----------|----------|
| **IMPLEMENTED** | Full Stages 1–18 + packaging; FastAPI, engines, agent, UI, CI |
| **DOCUMENTED** | Azure mapping (Stage 19) — not live-deployed |
| **SIMULATED** | Acme Financial Services inventory, metrics, architecture docs |
| **ASSUMED** | Cost model rates (Stage 9+) |

---

## What this system does (target)

```
Enterprise Data → Discovery → Validation → Inventory → Dependency Graph
→ Knowledge Base / RAG → Deterministic Analysis (score/risk/cost/waves)
→ AI Architect Agent → Human Approval → Migration Roadmap
→ Evaluation / Audit / Observability
```

The LLM does **not** own truth. Structured data + deterministic engines do. The agent investigates and recommends; humans approve.

---

## Stages 1–20 — What works today

- Repository layout (modular monolith)
- Pydantic Settings (`AIMA_*` env vars)
- FastAPI app with `/health` and `/ready`
- PostgreSQL via Docker Compose (`pgvector/pgvector:pg16`)
- **Enterprise ORM models + Pydantic schemas + Alembic migration**
- **Synthetic Acme portfolio** under `data/raw/acme` + docs under `data/documents/acme`
- Intentional data-quality defect catalog (`DQ-001`…`DQ-010`)
- **Ingestion pipeline** (`python -m app.ingestion`): parse → quality → normalize → dedupe → enrich → store
- Quality report detects planted defects; clean inventory loads into Postgres
- **Dependency graph** (`python -m app.graph`): NetworkX degree, betweenness, cycles, bottlenecks
- **Knowledge base / RAG** (`python -m app.rag`): chunk docs, embed, retrieve, cite evidence IDs
- **Modernization analysis** (`python -m app.analysis`): weighted scores + 6R (+Replace) candidates
- **Risk engine** (`python -m app.risk`): likelihood×impact findings, severity, evidence, mitigation
- **Cost engine** (`python -m app.cost`): ASSUMED low/base/high one-time + monthly bands
- **Wave planner** (`python -m app.migration`): dependency-aware waves 0–4
- **AI Architect agent** (`python -m app.agents`): tools + stub synthesizer + citations
- **Policy/HITL** (`app/auth`): SIMULATED roles + audit trail
- **Production API** (`/api/v1/...`): inventory, engines, recommend, approve
- **Evaluation** (`python -m app.evaluation`): measured golden scenarios (29/29)
- **Streamlit console** (`ui/streamlit`, optional `[ui]` extra)
- **CI** (`.github/workflows/ci.yml`)
- Structured JSON logging + agent/tool telemetry
- Abstraction hooks for storage and LLM (local vs Azure later)
- Unit + integration + evaluation tests (**146** passing)

---

## Quick start

### Prerequisites

- Python 3.12+
- Docker Desktop (or Docker Engine + Compose)

### 1. Clone and configure

```bash
cp .env.example .env
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

### 2. Start infrastructure + API (recommended)

Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/):

```bash
docker compose -f docker/docker-compose.yml up --build
```

- API: http://localhost:8000  
- Docs: http://localhost:8000/docs  
- Health: http://localhost:8000/health  
- Ready: http://localhost:8000/ready  

### 3. Run API locally (without Docker)

If PostgreSQL is already running locally, create DB/user `aima`/`aima`, copy `.env.example` → `.env`, then:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or DB in Docker + API on the host:

```bash
docker compose -f docker/docker-compose.yml up db -d
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Ingest synthetic Acme inventory (Stage 4)

With Postgres available and `.env` configured:

```bash
python -m app.ingestion
```

Dry-run (quality report only, no DB write):

```bash
python -m app.ingestion --no-persist
```

### 5. Analyze dependency graph (Stage 5)

```bash
python -m app.graph
python -m app.graph --from-db
```

### 6. Ingest & query knowledge base (Stage 6)

```bash
alembic upgrade head
python -m app.rag ingest
python -m app.rag query "Which systems can enter Wave 1?"
```

### 7. Modernization analysis (Stage 7)

```bash
python -m app.analysis
python -m app.analysis --from-db
```

### 8. Risk analysis (Stage 8)

```bash
python -m app.risk
python -m app.risk --from-db --persist
```

### 9. Cost estimates (Stage 9)

```bash
python -m app.cost
python -m app.cost --from-db --persist
```

### 10. Waves / agent / eval (Stages 10–14)

```bash
python -m app.migration
python -m app.agents --application-id APP-PAY-001
python -m app.evaluation
```

### 11. API + optional UI (Stages 13 / 17)

```bash
uvicorn app.main:app --reload
# optional: pip install -e ".[ui]" && streamlit run ui/streamlit/app.py
```

### 12. Tests

```bash
pytest
```

Full suite when Stages 10–20 landed: **146 tests passed**. Stage 14 measured eval: **29/29**.

Demo path: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

---

## Technology choices (why)

| Technology | Role | Why |
|------------|------|-----|
| Python 3.12+ | Language | AI/data ecosystem, typing maturity |
| FastAPI | API | Typed contracts, OpenAPI, async-ready |
| Pydantic v2 | Validation | Shared schemas for API + AI structured output |
| SQLAlchemy + PostgreSQL | Persistence | Enterprise inventory + RAG embeddings (JSONB; pgvector-ready image) |
| Docker Compose | Local runtime | Reproducible without Azure spend |
| structlog | Observability base | Machine-readable logs with correlation IDs |
| NetworkX / LangGraph / Streamlit | Graph now; agent/UI later | Topology analysis; controlled agent; console |

---

## Demonstrated vs simulated vs assumed

| Category | Examples |
|----------|----------|
| **Demonstrated** | Config, health/ready, Docker Postgres, logging, tests (Stage 1) |
| **Simulated** | Enterprise inventory, migration outcomes (later stages) |
| **Assumed** | Cost model rates, Azure pricing bands (later; documented assumptions) |
| **Future production** | Azure OpenAI, Blob, Container Apps, CMDB/ServiceNow connectors |

---

## Documentation map (learning system)

| Doc | Purpose |
|-----|---------|
| [docs/MASTER_DOCUMENTATION.md](docs/MASTER_DOCUMENTATION.md) | **project textbook** — complete story + links to everything |
| [docs/PROJECT_ROADMAP.md](docs/PROJECT_ROADMAP.md) | **Master plan** Stages 1–20 + status table |
| [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md) | Teach the whole project in simple language |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture (implemented vs planned) |
| [docs/DATA_ARCHITECTURE.md](docs/DATA_ARCHITECTURE.md) | Data & pipelines |
| [docs/AI_ARCHITECTURE.md](docs/AI_ARCHITECTURE.md) | LLM / RAG / agent design |
| [docs/ARCHITECTURE_DECISIONS.md](docs/ARCHITECTURE_DECISIONS.md) | Why we chose X (interview answers) |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Terms in simple + interview form |
| [docs/INTERVIEW_PREP.md](docs/INTERVIEW_PREP.md) | Q&A bank by topic |
| [docs/FINAL_INTERVIEW_GUIDE.md](docs/FINAL_INTERVIEW_GUIDE.md) | ~30 minute spoken walkthrough |
| [docs/SECURITY.md](docs/SECURITY.md) | Security assumptions |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Eval plan (measured only) |
| [docs/stages/](docs/stages/) | Per-stage learning units (`STAGE_01`…`STAGE_20`) |

---

## Project structure (Stage 1)

```
app/           # Application code (modular monolith)
data/          # Raw / processed / scenarios / documents
tests/         # unit / integration / e2e
docs/          # Architecture + interview study guide
docker/        # Dockerfile + Compose
scripts/       # Operational helpers
```

---

## License

MIT (portfolio / educational use). Synthetic data only.
