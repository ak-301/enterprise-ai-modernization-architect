"""Stage 15 — failure and resilience checks."""

from __future__ import annotations

import pytest
from app.agents.models import ApplicationNotFoundError
from app.agents.pipeline import run_architect_for_app
from app.cost.pipeline import estimate_project_costs_from_db
from app.main import create_app
from app.migration.pipeline import plan_project_waves_from_db
from app.risk.pipeline import assess_project_risks_from_db
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_missing_project_raises_on_engines(db_session: Session) -> None:
    with pytest.raises(ValueError, match="not found"):
        assess_project_risks_from_db(db_session, "PROJ-MISSING")
    with pytest.raises(ValueError, match="not found"):
        estimate_project_costs_from_db(db_session, "PROJ-MISSING")
    with pytest.raises(ValueError, match="not found"):
        plan_project_waves_from_db(db_session, "PROJ-MISSING")


def test_unknown_application_fails_safe() -> None:
    with pytest.raises(ApplicationNotFoundError):
        run_architect_for_app("APP-DOES-NOT-EXIST")


def test_api_unauthorized_approval() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/recommendations/REC-FAKE/approve",
        headers={"X-Role": "viewer"},
    )
    assert response.status_code in {401, 403, 404}


def test_api_architect_missing_recommendation() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/recommendations/REC-DOES-NOT-EXIST/approve",
        headers={"X-Role": "architect", "X-Actor": "tester"},
    )
    assert response.status_code in {404, 409}


def test_ready_endpoint_reports_db() -> None:
    client = TestClient(create_app())
    response = client.get("/ready")
    assert response.status_code in {200, 503}
    body = response.json()
    assert "status" in body or "components" in body or "ready" in str(body).lower()
