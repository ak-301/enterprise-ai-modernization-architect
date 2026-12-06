"""Explicit LangGraph-style state machine (no ``langgraph`` dependency)."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping

from app.agents.models import STEP_ORDER, AgentState, AgentStep
from app.agents.steps import STEP_HANDLERS, StepHandler
from app.observability.telemetry import log_agent_run, new_agent_run_id, tool_span

# Linear edges; any step that sets ``state.error`` short-circuits to END.
EDGES: dict[AgentStep, AgentStep] = {
    current: following
    for current, following in zip(STEP_ORDER, (*STEP_ORDER[1:], AgentStep.END), strict=True)
}


class ArchitectGraph:
    """Nodes = step handlers, edges = fixed successors, conditional edge on error."""

    def __init__(
        self,
        handlers: Mapping[AgentStep, StepHandler] | None = None,
        edges: Mapping[AgentStep, AgentStep] | None = None,
        *,
        entry: AgentStep = AgentStep.CLASSIFY,
    ) -> None:
        self.handlers = dict(handlers or STEP_HANDLERS)
        self.edges = dict(edges or EDGES)
        self.entry = entry

    def next_step(self, state: AgentState) -> AgentStep:
        if state.error:
            return AgentStep.END
        return self.edges.get(state.current_step, AgentStep.END)

    def run(
        self,
        state: AgentState,
        *,
        on_step: Callable[[AgentStep, AgentState], None] | None = None,
    ) -> AgentState:
        agent_run_id = new_agent_run_id()
        started = time.perf_counter()
        state.current_step = self.entry
        visited: list[AgentStep] = []
        while state.current_step != AgentStep.END:
            step = state.current_step
            if step in visited:  # defensive: the graph must stay acyclic
                raise RuntimeError(f"State machine revisited step {step.value}")
            visited.append(step)
            with tool_span(f"agent_step:{step.value}", agent_run_id=agent_run_id):
                self.handlers[step](state)
            if on_step:
                on_step(step, state)
            state.current_step = self.next_step(state)
        evidence: list[str] = []
        if state.result is not None:
            evidence = list(state.result.evidence_ids)
        log_agent_run(
            agent_run_id=agent_run_id,
            application_id=state.application_id,
            steps=[s.value for s in visited],
            evidence_ids=evidence,
            status="error" if state.error else "ok",
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return state
