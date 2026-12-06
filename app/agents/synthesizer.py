"""Stub (no-LLM) synthesizer: tool payloads → MigrationRecommendation-shaped result.

Every number and evidence ID is copied from a tool payload. Evidence IDs are additionally
checked against the allow-list of IDs the tools returned; anything else is dropped.
"""

from __future__ import annotations

from typing import Any

from app.agents.models import AgentState, CitationCheck, RecommendationResult
from app.auth.policy import apply_recommendation_policy
from app.models.enums import ModernizationStrategy, RecommendationStatus
from app.rag.cite import validate_citations

SYNTHESIZER_NAME = "stub"
TOP_FINDINGS = 3
_GRAPH_DETAIL_KEYS = (
    "in_degree",
    "out_degree",
    "betweenness",
    "is_hub",
    "is_bottleneck",
    "signals",
)


def recommendation_external_id(application_id: str) -> str:
    return f"REC-{application_id}"


def _ordered_unique(*groups: list[str]) -> list[str]:
    seen: list[str] = []
    for group in groups:
        for item in group:
            if item not in seen:
                seen.append(item)
    return seen


def _top_findings(risk: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = list(risk.get("findings", []))
    return findings[:TOP_FINDINGS]


def _risks_summary(risk: dict[str, Any]) -> str | None:
    top = _top_findings(risk)
    if not top:
        return None
    lines = [
        f"{risk.get('finding_count', len(top))} risk finding(s); "
        f"max score {risk.get('max_score')} (formula: {risk.get('formula')})."
    ]
    for f in top:
        lines.append(f"- [{f['severity']}] {f['title']} (score {f['score']})")
    return "\n".join(lines)


def _assumptions(state: AgentState) -> str:
    lines = [
        "Strategy and confidence come from the deterministic Stage 7 rules; "
        "this synthesizer is a stub (no LLM generation).",
    ]
    disclaimer = state.cost.get("disclaimer")
    if disclaimer:
        lines.append(str(disclaimer))
    lines.extend(str(a) for a in state.cost.get("assumptions", []) if a != disclaimer)
    if state.retrieval.get("insufficient_evidence", True):
        lines.append("Insufficient retrieval evidence: no knowledge-base chunk met the threshold.")
    return "\n".join(lines)


def _reasoning(state: AgentState, primary: dict[str, Any]) -> str:
    app = state.application
    graph = state.graph
    cost = state.cost
    parts = [
        f"{app.get('name')} ({state.application_id}) runs {app.get('technology')} "
        f"{app.get('version')} with {app.get('criticality')} criticality "
        f"({app.get('deployment_model')}).",
        f"Modernization score {state.strategy.get('modernization_score')}/100. "
        f"Primary strategy {primary['strategy']}: {primary['rationale']}",
    ]
    if graph.get("found"):
        signals = ", ".join(graph.get("signals", [])) or "none"
        parts.append(
            f"Dependency graph: in-degree {graph['in_degree']}, out-degree {graph['out_degree']}, "
            f"signals: {signals}."
        )
    top = _top_findings(state.risk)
    if top:
        parts.append(f"Top risk: {top[0]['title']} (score {top[0]['score']}).")
    if cost.get("found"):
        parts.append(
            f"ASSUMED cost ({cost['currency']}): one-time base {cost['one_time']['base']}, "
            f"monthly base {cost['monthly']['base']}."
        )
    if state.wave.get("found"):
        parts.append(
            f"Migration plan: wave {state.wave['wave_number']} ({state.wave['wave_name']}), "
            f"readiness {state.wave['membership']['readiness']}."
        )
    hits = state.retrieval.get("hits", [])
    if hits:
        cited = "; ".join(f"{h['evidence_id']} ({h.get('title')})" for h in hits)
        parts.append(f"Retrieved architecture evidence: {cited}.")
    else:
        parts.append("Insufficient evidence retrieved from the knowledge base.")
    return " ".join(parts)


def _details(state: AgentState) -> dict[str, Any]:
    return {
        "classification": state.classification,
        "modernization_score": state.strategy.get("modernization_score"),
        "factors": state.strategy.get("factors", []),
        "candidates": state.strategy.get("candidates", []),
        "dependencies": {
            "upstream_application_ids": state.dependencies.get("upstream_application_ids", []),
            "downstream_application_ids": state.dependencies.get("downstream_application_ids", []),
            "dependency_ids": state.dependencies.get("dependency_ids", []),
        },
        "graph": {k: state.graph.get(k) for k in _GRAPH_DETAIL_KEYS},
        "risk": {
            "max_score": state.risk.get("max_score"),
            "finding_count": state.risk.get("finding_count"),
            "top_findings": [
                {
                    "external_id": f["external_id"],
                    "title": f["title"],
                    "severity": f["severity"],
                    "score": f["score"],
                    "evidence_ids": f["evidence_ids"],
                }
                for f in _top_findings(state.risk)
            ],
        },
        "cost": {
            k: state.cost.get(k)
            for k in ("currency", "one_time", "monthly", "confidence", "disclaimer")
        },
        "wave": {
            k: state.wave.get(k) for k in ("wave_number", "wave_external_id", "wave_name")
        },
        "retrieval": {
            "query": state.retrieval.get("query"),
            "hits": [
                {
                    "evidence_id": h["evidence_id"],
                    "title": h.get("title"),
                    "score": h["score"],
                }
                for h in state.retrieval.get("hits", [])
            ],
        },
    }


def synthesize_recommendation(state: AgentState) -> RecommendationResult:
    primary = state.strategy["primary_strategy"]
    claimed = _ordered_unique(
        list(primary.get("evidence_ids", [])),
        list(state.retrieval.get("evidence_ids", [])),
        list(state.risk.get("evidence_ids", [])),
    )
    valid, invented = validate_citations(claimed, allowed_ids=state.tool_evidence_ids())
    criticality = str(state.application.get("criticality") or "medium")
    status = apply_recommendation_policy(RecommendationStatus.DRAFT, criticality=criticality)
    return RecommendationResult(
        external_id=recommendation_external_id(state.application_id),
        application_id=state.application_id,
        application_name=str(state.application.get("name") or ""),
        project_external_id=state.project_id,
        criticality=criticality,
        strategy=ModernizationStrategy(primary["strategy"]),
        confidence=float(primary["confidence"]),
        reasoning=_reasoning(state, primary),
        assumptions=_assumptions(state),
        risks_summary=_risks_summary(state.risk),
        alternatives=[str(a) for a in primary.get("alternatives", [])],
        evidence_ids=valid,
        status=status,
        insufficient_evidence=not valid or bool(state.retrieval.get("insufficient_evidence", True)),
        synthesizer=SYNTHESIZER_NAME,
        source=str(state.application.get("source", "acme_file")),
        citation_check=CitationCheck(valid=valid, invented=invented),
        details=_details(state),
    )
