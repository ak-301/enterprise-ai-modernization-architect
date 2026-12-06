"""Unit tests for Stage 11 tools + architect agent (Acme file path, no DB)."""

from __future__ import annotations

import pytest
from app.agents.__main__ import main as agent_cli
from app.agents.graph import EDGES, ArchitectGraph
from app.agents.models import STEP_ORDER, AgentState, AgentStep, ApplicationNotFoundError
from app.agents.pipeline import run_agent, run_architect_for_app
from app.analysis.pipeline import analyze_acme_portfolio
from app.migration.pipeline import plan_acme_waves
from app.models.enums import ModernizationStrategy, RecommendationStatus
from app.rag.chunking import chunk_acme_documents
from app.tools import (
    TOOL_REGISTRY,
    calculate_cost,
    calculate_risk,
    evaluate_modernization_strategy,
    generate_migration_wave,
    get_application,
    query_dependency_graph,
    retrieve_architecture_docs,
    search_dependencies,
)

APP_ID = "APP-PAY-001"


def test_registry_exposes_all_eight_tools() -> None:
    assert set(TOOL_REGISTRY) == {
        "get_application",
        "search_dependencies",
        "query_dependency_graph",
        "retrieve_architecture_docs",
        "evaluate_modernization_strategy",
        "calculate_risk",
        "calculate_cost",
        "generate_migration_wave",
    }


def test_get_application_acme_file() -> None:
    payload = get_application(APP_ID)
    assert payload["found"] is True
    assert payload["source"] == "acme_file"
    assert payload["criticality"] == "critical"
    assert payload["service_count"] >= 1


def test_unknown_application_not_found_for_every_tool() -> None:
    for name in (
        "get_application",
        "query_dependency_graph",
        "evaluate_modernization_strategy",
        "calculate_risk",
        "calculate_cost",
        "generate_migration_wave",
    ):
        assert TOOL_REGISTRY[name]("APP-NOPE-999")["found"] is False, name
    assert search_dependencies("APP-NOPE-999")["found"] is False


def test_search_dependencies_matches_graph_degrees() -> None:
    deps = search_dependencies(APP_ID)
    graph = query_dependency_graph(APP_ID)
    assert "APP-PORTAL-001" in deps["upstream_application_ids"]
    assert "APP-IDP-001" in deps["downstream_application_ids"]
    assert graph["in_degree"] == len(deps["upstream"])
    assert graph["out_degree"] == len(deps["downstream"])
    assert graph["degree"] == graph["in_degree"] + graph["out_degree"]


def test_query_dependency_graph_signals() -> None:
    graph = query_dependency_graph(APP_ID)
    assert graph["is_hub"] is True
    assert "hub" in graph["signals"]
    assert query_dependency_graph("APP-PORTAL-001")["is_hub"] is False


def test_retrieve_architecture_docs_returns_known_chunk_ids() -> None:
    payload = retrieve_architecture_docs("payment replatform migration security")
    known = {d.evidence_id for d in chunk_acme_documents()}
    assert payload["found"] is True
    assert payload["evidence_ids"]
    assert set(payload["evidence_ids"]) <= known


def test_engine_tools_match_underlying_engines() -> None:
    analysis = analyze_acme_portfolio()
    expected = next(a for a in analysis.assessments if a.application_id == APP_ID)
    strategy = evaluate_modernization_strategy(APP_ID)
    assert strategy["primary_strategy"]["strategy"] == expected.primary_strategy.strategy.value
    assert strategy["modernization_score"] == round(expected.modernization_score, 2)

    risk = calculate_risk(APP_ID)
    assert risk["finding_count"] == len(risk["findings"])
    scores = [f["score"] for f in risk["findings"]]
    assert scores == sorted(scores, reverse=True)
    assert risk["max_score"] == max(scores, default=0.0)

    cost = calculate_cost(APP_ID)
    assert "ASSUMED" in cost["disclaimer"]
    assert cost["one_time"]["low"] <= cost["one_time"]["base"] <= cost["one_time"]["high"]


def test_generate_migration_wave_matches_plan() -> None:
    plan = plan_acme_waves()
    expected = next(
        w.wave_number
        for w in plan.waves
        for m in w.memberships
        if m.application_id == APP_ID
    )
    payload = generate_migration_wave(APP_ID)
    assert payload["wave_number"] == expected
    assert payload["membership"]["application_id"] == APP_ID


def test_state_machine_edges_follow_required_order() -> None:
    assert STEP_ORDER == (
        AgentStep.CLASSIFY,
        AgentStep.GATHER,
        AgentStep.ANALYZE,
        AgentStep.RETRIEVE,
        AgentStep.RISK_COST,
        AgentStep.RECOMMEND,
    )
    assert EDGES[AgentStep.RECOMMEND] == AgentStep.END
    assert EDGES[AgentStep.CLASSIFY] == AgentStep.GATHER


def test_agent_recommendation_for_critical_app() -> None:
    result = run_architect_for_app(APP_ID)
    analysis = analyze_acme_portfolio()
    expected = next(a for a in analysis.assessments if a.application_id == APP_ID)

    assert [t.step for t in result.trace] == [s.value for s in STEP_ORDER]
    assert result.strategy == expected.primary_strategy.strategy
    assert result.confidence == expected.primary_strategy.confidence
    assert result.status == RecommendationStatus.PENDING_APPROVAL
    assert result.synthesizer == "stub"
    assert result.external_id == f"REC-{APP_ID}"
    assert result.reasoning and result.risks_summary and result.assumptions
    assert result.alternatives == list(expected.primary_strategy.alternatives)


def test_agent_evidence_ids_are_never_invented() -> None:
    state = run_agent(APP_ID)
    assert state.result is not None
    result = state.result
    known_chunks = {d.evidence_id for d in chunk_acme_documents()}
    assert result.evidence_ids
    assert set(result.evidence_ids) <= state.tool_evidence_ids()
    assert set(result.evidence_ids) <= known_chunks
    assert result.citation_check.invented == []


def test_agent_low_criticality_stays_draft() -> None:
    result = run_architect_for_app("APP-STALE-001")
    assert result.criticality == "low"
    assert result.status == RecommendationStatus.DRAFT
    assert isinstance(result.strategy, ModernizationStrategy)


def test_agent_unknown_application_short_circuits() -> None:
    state = run_agent("APP-NOPE-999")
    assert state.error and "not found" in state.error
    assert state.result is None
    assert [t.step for t in state.trace] == ["classify"]
    with pytest.raises(ApplicationNotFoundError):
        run_architect_for_app("APP-NOPE-999")


def test_custom_query_is_used_for_retrieval() -> None:
    state = run_agent(APP_ID, query="disaster recovery")
    assert state.retrieval["query"] == "disaster recovery"


def test_graph_rejects_cycles() -> None:
    graph = ArchitectGraph(
        handlers={AgentStep.CLASSIFY: lambda _s: None},
        edges={AgentStep.CLASSIFY: AgentStep.CLASSIFY},
    )
    with pytest.raises(RuntimeError):
        graph.run(AgentState(application_id=APP_ID, project_id="PROJ-ACME-001"))


def test_cli_prints_summary(capsys: pytest.CaptureFixture[str]) -> None:
    assert agent_cli(["--application-id", APP_ID, "--no-report"]) == 0
    out = capsys.readouterr().out
    assert '"application_id": "APP-PAY-001"' in out
    assert '"persisted": false' in out


def test_cli_rejects_persist_without_from_db() -> None:
    assert agent_cli(["--application-id", APP_ID, "--persist", "--no-report"]) == 2


def test_cli_unknown_application_fails() -> None:
    assert agent_cli(["--application-id", "APP-NOPE-999", "--no-report"]) == 1
