# Stage 08 — Risk Engine

## 1. Status

**COMPLETED**

Verified with unit + integration tests. Full suite: **72 pytest tests passed** when Stage 8 landed.

## 2. What are we building?

Multi-dimension risk findings with **likelihood**, **impact**, **score**, **severity**, **evidence IDs**, and **mitigation**.

## 3. Why are we building it?

Architects need comparable risk language across apps.

## 4. What problem does it solve?

Vague “this feels risky” without methodology.

## 5. Concepts I need to understand first

### Likelihood / Impact

**Simple:** Each rated 1–5.  
**Formula:** `score = likelihood * impact` (range 1–25).

### Severity bands

| Score | Severity |
|-------|----------|
| 1–4 | low |
| 5–9 | medium |
| 10–15 | high |
| 16–25 | critical |

### Risk categories

technical · operational · security · compliance · data · dependency · business · migration_complexity

### Mitigation

**Simple:** A concrete next action string attached to each finding (not an LLM essay).

## 6. Technologies used

Pure Python rules in `app/risk`, reusing Stage 4 inventory, Stage 5 graph degrees/cycles, and Stage 3 tech catalog. Optional persistence into Stage 2 `risks` table.

## 7. Architecture

```
Clean Acme inventory + graph signals
        ↓
rule engine (unsupported tech, hubs, sensitive data, cycles, ownership…)
        ↓
likelihood × impact → severity
        ↓
PortfolioRiskReport (+ optional JSON + DB persist)
```

CLI:

```bash
python -m app.risk
python -m app.risk --from-db --persist
```

## 8. Implementation

Shipped:

1. `app/risk/` scoring, rules, pipeline, CLI  
2. Deterministic findings with evidence hooks (`DOC-SEC-014#1`, `DOC-MIG-008#1`, …)  
3. Persist path into `risks` ORM table  
4. Unit + integration tests  

**Not shipped:** Cost engine (Stage 9), wave planner (Stage 10), agent narration (Stage 11).

## 9. Files

| Path | Responsibility |
|------|----------------|
| `app/risk/scoring.py` | Formula + severity bands |
| `app/risk/rules.py` | Finding generation |
| `app/risk/pipeline.py` | Acme/DB orchestration + persist |
| `tests/unit/test_risk_engine.py` | Unit tests |
| `tests/integration/test_risk_engine_db.py` | Persist integration |

## 10. Example

```python
from app.risk import assess_acme_risks, risk_summary

report = assess_acme_risks()
print(risk_summary(report))
# Identity hub + sensitive data → high dependency/security scores
```

## 11–13. Failures & decisions

- Missing DB project → `ValueError`  
- LLM never invents likelihood/impact  
- Evidence IDs are hooks to Stage 6 docs  

## 14–15. Alternatives / learning

Reject “ask the model how risky it is.” Comparable scores need a published formula.

## 18. 30-second explanation

“Stage 8 is a deterministic risk engine. It emits categorized findings with likelihood × impact scores, severity bands, mitigations, and evidence IDs — so architects compare apps with methodology, not vibes.”

## 19. 2-minute explanation

“We turn inventory and graph signals into risks: unsupported runtimes, missing owners, dependency hubs, cycles, sensitive databases, critical money-paths. Each finding has likelihood and impact on a 1–5 scale; score is the product; severity bands are documented. Findings can be written to Postgres for later APIs and the agent. The model may explain a risk later — it does not invent the score.”

## 22. Stage summary

- Status: **COMPLETED**  
- Next: Stage 10 Migration Wave Planner (Stage 9 COMPLETED)
