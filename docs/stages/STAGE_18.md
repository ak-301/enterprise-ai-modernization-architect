# Stage 18 — CI/CD

## 1. Status

**COMPLETED**

Verified as part of the Stages 10–20 completion pass. Full suite: **146 pytest tests passed**. Stage 14 measured evaluation: **29/29 scenarios passed**.

## 2. What are we building?

Ruff + pytest + Postgres service

## 3–4. Why / problem

Completes the portfolio end-to-end story: engines → agent → governance → API → eval → UI → CI → Azure story → interview packaging.

## 5. Concepts

See [GLOSSARY.md](../GLOSSARY.md) and [AI_ARCHITECTURE.md](../AI_ARCHITECTURE.md) for agent/tool/policy terms. Honesty labels: **SIMULATED** Acme data, **ASSUMED** costs, **MEASURED** eval counts only.

## 6. Technologies

**.github/workflows/ci.yml**

## 7. Architecture

Inputs from earlier stages → Stage 18 processing → outputs for later stages / demo.

## 8. Implementation

Shipped for Stage 18. Details live in code under `.github/workflows/ci.yml`.

**Not claimed:** Live Azure deployment, live OpenAI spend in CI, production SSO/Key Vault.

## 9. Files

Primary: `.github/workflows/ci.yml`

## 18. 30-second explanation

“Stage 18 is CI/CD. It is implemented in this repo at portfolio MVP depth — Ruff + pytest + Postgres service.”

## 22. Stage summary

- Status: **COMPLETED**
- Goal: Ruff + pytest + Postgres service
