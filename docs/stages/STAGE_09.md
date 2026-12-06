# Stage 09 — Cost Engine

## 1. Status

**COMPLETED**

Verified with unit + integration tests. Full suite: **79 pytest tests passed** when Stage 9 landed.

## 2. What are we building?

Transparent **low / base / high** cost model with visible **ASSUMED** rates — one-time and monthly run-rate.

## 3. Why are we building it?

Stakeholders ask “what will this cost?” Architects need honest ranges, not fake precision.

## 4. What problem does it solve?

Pretending to predict exact Azure bills.

## 5. Concepts I need to understand first

### Assumption (ASSUMED)

**Simple:** Published model rates we chose for the portfolio demo — not measured invoices.

### One-time vs run-rate

**Simple:** One-time = engineering / testing / migration (plus replace licenses). Monthly = compute / storage / database / networking / operational.

### Uncertainty range

**Simple:** Every category base is expanded with `low = base × 0.75`, `high = base × 1.45`.

### Strategy-aware sizing

**Simple:** Stage 7 primary strategy multiplies effort and run-rate (retire cheap; refactor expensive).

## 6. Technologies used

Pure Python arithmetic in `app/cost`, reusing Stage 4 inventory, Stage 5 degrees, and Stage 7 strategy selection. Optional persistence into Stage 2 `cost_estimates`.

## 7. Architecture

```
Clean Acme inventory + graph degrees + Stage 7 strategy
        ↓
ASSUMED rates × size units × criticality × strategy multipliers
        ↓
category lines → one-time + monthly low/base/high
        ↓
PortfolioCostReport (+ optional JSON + DB persist)
```

CLI:

```bash
python -m app.cost
python -m app.cost --from-db --persist
```

## 8. Implementation

Shipped:

1. `app/cost/` rates, estimate, pipeline, CLI  
2. Categories: compute, storage, database, networking, engineering, testing, migration, operational (+ replace_license when needed)  
3. Persist path into `cost_estimates` ORM table  
4. Unit + integration tests  

**Not shipped:** Wave planner (Stage 10), agent narration (Stage 11), Azure Cost Management connectors.

## 9. Files

| Path | Responsibility |
|------|----------------|
| `app/cost/rates.py` | Published ASSUMED rates + multipliers |
| `app/cost/estimate.py` | Per-app band math |
| `app/cost/pipeline.py` | Acme/DB orchestration + persist |
| `tests/unit/test_cost_engine.py` | Unit tests |
| `tests/integration/test_cost_engine_db.py` | Persist integration |

## 10. Example

```python
from app.cost import estimate_acme_costs, cost_summary

report = estimate_acme_costs()
print(cost_summary(report))
# Payment typically tops year-1 base (critical + coupled)
```

## 11–13. Failures & decisions

- Missing DB project → `ValueError`  
- LLM never invents unit rates  
- Confidence capped (≤ 0.85) because the model is ASSUMED  

## 14–15. Alternatives / learning

Reject “ask the model for a dollar figure.” Comparable estimates need published assumptions.

## 18. 30-second explanation

“Stage 9 is an ASSUMED cost engine. It publishes rates, sizes apps from inventory and graph signals, applies Stage 7 strategy multipliers, and returns low/base/high one-time and monthly bands — never fake Azure invoices.”

## 19. 2-minute explanation

“We answer ‘what will this cost?’ with humility. Rates live in `app/cost/rates.py` and are labeled ASSUMED. Size units grow with services, databases, APIs, and dependency degree. Strategy matters: retire is cheap; refactor and mainframe paths cost more. Sensitive databases inflate the database line. Every category expands to a low/base/high band. Estimates can persist to Postgres for later APIs and the agent. The model may explain a band later — it does not invent the dollars.”

## 22. Stage summary

- Status: **COMPLETED**  
- Next: complete (Stages 10–20 COMPLETED)
