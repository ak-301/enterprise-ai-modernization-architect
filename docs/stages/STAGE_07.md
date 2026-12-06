# Stage 07 — Modernization Analysis Engine

## 1. Status

**COMPLETED**

Verified with unit + integration tests. Full suite: **66 pytest tests passed** when Stage 7 landed.

## 2. What are we building?

Deterministic **modernization pressure scores** and ordered **6R (+ Replace)** strategy candidates with transparent factor weights and evidence ID hooks.

## 3. Why are we building it?

Strategy choice needs transparent factors, not vibes.

## 4. What problem does it solve?

Black-box “the model said replatform.”

## 5. Concepts I need to understand first

### 6 Rs (+ Replace)

**Simple:** Rehost, Replatform, Refactor, Repurchase, Retire, Retain — plus Replace when the stack must be succeeded.  
**Interview:** Candidates come from rules + scores; the LLM may later *explain*, not invent the ranking.

### Weighted score

**Simple:** Each factor is 0–100; multiply by a published weight; sum.  
**Weights (sum=1.0):** age 0.15 · tech_lifecycle 0.25 · complexity 0.15 · dependency_coupling 0.20 · cloud_readiness_gap 0.15 · technical_debt 0.10

### Cloud readiness gap

**Simple:** How far the current deployment is from cloud-native (mainframe/on-prem → high gap).

### Technical debt signals

**Simple:** Stale/retired notes, unsupported runtimes (VB6), missing owners, invalid versions.

## 6. Technologies used

### Pure Python rules + scoring

- **What:** Deterministic functions in `app/analysis`  
- **Why:** Testable, auditable arithmetic  
- **How:** Factors → weighted score → strategy rules; optional graph degrees from Stage 5

## 7. Architecture

```
Stage 4 clean inventory (+ Stage 5 graph degrees)
        ↓
factor scores (age, lifecycle, complexity, coupling, readiness gap, debt)
        ↓
weighted modernization_score (0-100)
        ↓
ordered 6R (+Replace) candidates + evidence ID hooks
        ↓
PortfolioAnalysis JSON (optional data/processed/acme/modernization_analysis.json)
```

CLI: `python -m app.analysis` / `python -m app.analysis --from-db`

## 8. Implementation

Shipped:

1. `app/analysis/` — factors, strategies, pipeline, CLI  
2. Acme portfolio analysis without DB; DB path after Stage 4 ingest  
3. Uses NetworkX in/out degree for coupling  
4. Technology catalog lifecycle (version-aware for .NET 6 vs 8)  
5. Evidence hooks to synthetic policy chunk IDs (`DOC-MIG-008#1`, …)  
6. Unit + integration tests

**Not shipped:** Persisting `MigrationRecommendation` rows via API (Stage 13); LLM narrative (Stage 11); risk/cost engines (Stages 8–9).

## 9. Files

| Path | Responsibility |
|------|----------------|
| `app/analysis/factors.py` | Factor scores + weights |
| `app/analysis/strategies.py` | 6R (+Replace) rules |
| `app/analysis/pipeline.py` | Portfolio orchestration |
| `app/analysis/__main__.py` | CLI |
| `tests/unit/test_modernization_analysis.py` | Unit tests |
| `tests/integration/test_modernization_analysis_db.py` | DB integration |

## 10. Example

```python
from app.analysis import analyze_acme_portfolio, analysis_summary

analysis = analyze_acme_portfolio()
print(analysis_summary(analysis))
# APP-STALE-001 → retire; APP-MF-001 → retain; payments/loans → replatform/refactor…
```

## 11. Failure scenarios

- Missing project in DB → `ValueError`  
- Unknown tech → neutral lifecycle factor (not invented)  
- Duplicate apps already removed by Stage 4 dedupe

## 12. How we handle failures

Prefer explicit rules and published weights. Never ask an LLM for the score.

## 13. Important engineering decisions

- Higher score = higher modernization **pressure** (not “quality”)  
- Critical mainframe adapters **retain** before replace  
- Stale low-criticality apps **retire**  
- Strategy list is ordered; primary = first candidate  
- Evidence IDs are hooks to Stage 6 docs — not free-text invention

## 14. Alternatives

| Alternative | Why rejected |
|-------------|--------------|
| LLM picks 6R | Non-deterministic; un-auditable |
| Single binary “migrate?” | Too coarse for portfolio planning |

## 15. What I learned

Transparent weights and rule order are the product. Interviewers should be able to recompute a score from the factor table.

## 16–17. Interview Q&A

1. **Produce?** Scorecards + ordered strategy candidates.  
2. **Why not LLM?** Math and policy gates stay in code.  
3. **Skip?** You get vibes-based replatform labels.  
4. **Test?** Fixture apps (VB6 retire, mainframe retain, .NET 8 vs 6).  

## 18. 30-second explanation

“Stage 7 is a deterministic modernization engine. It scores each Acme app on age, tech lifecycle, complexity, dependency coupling, cloud-readiness gap, and debt, then proposes ordered 6R (+Replace) candidates with evidence hooks — no black-box model math.”

## 19. 2-minute explanation

“After inventory and graph exist, Stage 7 answers ‘what should we do with this app?’ using published weights. Legacy Fax Bridge retires. The mainframe adapter retains while coupling is high. Payment/loan-style systems lean replatform or refactor. Document Management on end-of-support .NET 6 surfaces replace. Every factor has a rationale string so an architect can challenge the score. The AI agent later can narrate these candidates — it must not invent them.”

## 20–22. Summary

- Status: **COMPLETED**  
- Next: Stage 9 Cost Engine (Stage 8 COMPLETED)
