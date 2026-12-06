"""Stage 13 API response schemas (reuse ORM-backed schemas where possible)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agents.models import RecommendationResult
from app.schemas.analysis import ApprovalRead, MigrationRecommendationRead
from app.schemas.common import ORMModel

DataSource = Literal["database", "acme_file"]


class ProjectSummary(ORMModel):
    external_id: str
    name: str
    organization_name: str
    description: str | None = None
    industry: str | None = None
    source: DataSource = "database"


class ApplicationSummary(ORMModel):
    application_id: str
    name: str
    owner: str | None = None
    business_unit: str | None = None
    technology: str | None = None
    version: str | None = None
    criticality: str
    environment: str | None = None
    deployment_model: str | None = None
    age_years: float | None = None
    is_active: bool = True


class RecommendRequest(BaseModel):
    project_id: str = Field(default="PROJ-ACME-001", min_length=1, max_length=64)
    persist: bool = True
    query: str | None = Field(default=None, max_length=500)


class RecommendResponse(BaseModel):
    recommendation: RecommendationResult
    persisted: bool = False


class DecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


class DecisionResponse(BaseModel):
    recommendation: MigrationRecommendationRead
    approval: ApprovalRead
