"""State-machine step handlers: classify → gather → analyze → retrieve → risk_cost → recommend.

Each handler only calls registered tools (``app.tools``) and mutates ``AgentState``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.agents.models import AgentState, AgentStep, StepRecord
from app.agents.synthesizer import synthesize_recommendation
from app.auth.policy import load_policy
from app.tools import TOOL_REGISTRY

StepHandler = Callable[[AgentState], None]


def _call(state: AgentState, tool: str, tools_used: list[str], **kwargs: Any) -> dict[str, Any]:
    tools_used.append(tool)
    func = TOOL_REGISTRY[tool]
    result: dict[str, Any] = func(
        **kwargs,
        session=state.session,
        project_id=state.project_id,
    )
    return result


def _fail(state: AgentState, step: AgentStep, tools_used: list[str], detail: str) -> None:
    state.error = detail
    state.trace.append(
        StepRecord(step=step.value, status="error", tools=tools_used, detail=detail)
    )


def classify(state: AgentState) -> None:
    used: list[str] = []
    app = _call(state, "get_application", used, application_id=state.application_id)
    if not app.get("found"):
        _fail(state, AgentStep.CLASSIFY, used, f"Application not found: {state.application_id}")
        return
    state.application = app
    criticality = str(app["criticality"]).lower()
    policy = load_policy()
    state.classification = {
        "intent": "modernization_recommendation",
        "criticality": criticality,
        "is_critical": criticality == "critical",
        "requires_approval": criticality in policy.pending_approval_criticalities,
        "has_sensitive_database": bool(app.get("has_sensitive_database")),
        "deployment_model": app.get("deployment_model"),
    }
    state.trace.append(
        StepRecord(
            step=AgentStep.CLASSIFY.value,
            status="ok",
            tools=used,
            detail=f"criticality={criticality}",
        )
    )


def gather(state: AgentState) -> None:
    used: list[str] = []
    state.dependencies = _call(
        state, "search_dependencies", used, application_id=state.application_id
    )
    state.graph = _call(state, "query_dependency_graph", used, application_id=state.application_id)
    state.trace.append(
        StepRecord(
            step=AgentStep.GATHER.value,
            status="ok",
            tools=used,
            detail=(
                f"upstream={len(state.dependencies.get('upstream', []))} "
                f"downstream={len(state.dependencies.get('downstream', []))}"
            ),
        )
    )


def analyze(state: AgentState) -> None:
    used: list[str] = []
    state.strategy = _call(
        state, "evaluate_modernization_strategy", used, application_id=state.application_id
    )
    if not state.strategy.get("found") or not state.strategy.get("primary_strategy"):
        _fail(state, AgentStep.ANALYZE, used, "No strategy candidate produced for application")
        return
    primary = state.strategy["primary_strategy"]
    state.trace.append(
        StepRecord(
            step=AgentStep.ANALYZE.value,
            status="ok",
            tools=used,
            detail=f"primary={primary['strategy']}",
        )
    )


def build_retrieval_query(state: AgentState) -> str:
    if state.query:
        return state.query
    app = state.application
    primary = state.strategy["primary_strategy"]["strategy"]
    parts = [
        str(app.get("technology") or ""),
        str(app.get("deployment_model") or ""),
        primary,
        "migration architecture security",
    ]
    return " ".join(p for p in parts if p)


def retrieve(state: AgentState) -> None:
    used: list[str] = []
    state.retrieval = _call(
        state,
        "retrieve_architecture_docs",
        used,
        query=build_retrieval_query(state),
    )
    state.trace.append(
        StepRecord(
            step=AgentStep.RETRIEVE.value,
            status="ok",
            tools=used,
            detail=f"hits={len(state.retrieval.get('hits', []))}",
        )
    )


def risk_cost(state: AgentState) -> None:
    used: list[str] = []
    state.risk = _call(state, "calculate_risk", used, application_id=state.application_id)
    state.cost = _call(state, "calculate_cost", used, application_id=state.application_id)
    state.wave = _call(state, "generate_migration_wave", used, application_id=state.application_id)
    state.trace.append(
        StepRecord(
            step=AgentStep.RISK_COST.value,
            status="ok",
            tools=used,
            detail=(
                f"findings={state.risk.get('finding_count', 0)} "
                f"wave={state.wave.get('wave_number')}"
            ),
        )
    )


def recommend(state: AgentState) -> None:
    state.result = synthesize_recommendation(state)
    state.trace.append(
        StepRecord(step=AgentStep.RECOMMEND.value, status="ok", tools=[], detail="stub synthesizer")
    )
    state.result.trace = list(state.trace)


STEP_HANDLERS: dict[AgentStep, StepHandler] = {
    AgentStep.CLASSIFY: classify,
    AgentStep.GATHER: gather,
    AgentStep.ANALYZE: analyze,
    AgentStep.RETRIEVE: retrieve,
    AgentStep.RISK_COST: risk_cost,
    AgentStep.RECOMMEND: recommend,
}
