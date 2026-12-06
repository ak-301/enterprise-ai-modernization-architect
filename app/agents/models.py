"""Typed state + result for the Stage 11 architect agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models.enums import ModernizationStrategy, RecommendationStatus


class AgentStep(StrEnum):
    CLASSIFY = "classify"
    GATHER = "gather"
    ANALYZE = "analyze"
    RETRIEVE = "retrieve"
    RISK_COST = "risk_cost"
    RECOMMEND = "recommend"
    END = "end"


STEP_ORDER: tuple[AgentStep, ...] = (
    AgentStep.CLASSIFY,
    AgentStep.GATHER,
    AgentStep.ANALYZE,
    AgentStep.RETRIEVE,
    AgentStep.RISK_COST,
    AgentStep.RECOMMEND,
)


class StepRecord(BaseModel):
    step: str
    status: str  # ok | error
    tools: list[str] = Field(default_factory=list)
    detail: str | None = None


class CitationCheck(BaseModel):
    valid: list[str] = Field(default_factory=list)
    invented: list[str] = Field(default_factory=list)


class RecommendationResult(BaseModel):
    """MigrationRecommendation-shaped output of the stub synthesizer."""

    external_id: str
    application_id: str
    application_name: str
    project_external_id: str
    criticality: str
    strategy: ModernizationStrategy
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    assumptions: str | None = None
    risks_summary: str | None = None
    alternatives: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    status: RecommendationStatus = RecommendationStatus.DRAFT
    insufficient_evidence: bool = False
    synthesizer: str = "stub"
    source: str = "acme_file"
    citation_check: CitationCheck = Field(default_factory=CitationCheck)
    details: dict[str, Any] = Field(default_factory=dict)
    trace: list[StepRecord] = Field(default_factory=list)


@dataclass
class AgentState:
    """Mutable state threaded through the explicit state machine."""

    application_id: str
    project_id: str
    session: Session | None = field(default=None, repr=False)
    query: str | None = None
    classification: dict[str, Any] = field(default_factory=dict)
    application: dict[str, Any] = field(default_factory=dict)
    dependencies: dict[str, Any] = field(default_factory=dict)
    graph: dict[str, Any] = field(default_factory=dict)
    strategy: dict[str, Any] = field(default_factory=dict)
    retrieval: dict[str, Any] = field(default_factory=dict)
    risk: dict[str, Any] = field(default_factory=dict)
    cost: dict[str, Any] = field(default_factory=dict)
    wave: dict[str, Any] = field(default_factory=dict)
    trace: list[StepRecord] = field(default_factory=list)
    current_step: AgentStep = AgentStep.CLASSIFY
    error: str | None = None
    result: RecommendationResult | None = None

    @property
    def from_db(self) -> bool:
        return self.session is not None

    def tool_evidence_ids(self) -> set[str]:
        """Every evidence ID actually returned by a tool call (the allow-list)."""
        allowed: set[str] = set()
        allowed.update(self.strategy.get("evidence_ids", []))
        allowed.update(self.risk.get("evidence_ids", []))
        allowed.update(self.retrieval.get("evidence_ids", []))
        return allowed


class ApplicationNotFoundError(LookupError):
    """The requested application is not in the Acme files / project database."""
