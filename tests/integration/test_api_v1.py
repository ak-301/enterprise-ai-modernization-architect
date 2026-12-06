"""Integration tests for Stage 13 /api/v1 routes (TestClient + PostgreSQL).

API tests run inside an outer transaction (SAVEPOINT mode) so route-level ``commit()``
calls never leak data into the shared database.
"""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

import pytest
from app.agents.pipeline import persist_recommendation, run_architect_for_app
from app.auth import (
    InvalidTransitionError,
    PermissionDeniedError,
    Role,
    approve_recommendation,
    list_audit_events,
    reject_recommendation,
)
from app.database.session import engine, get_db
from app.ingestion.pipeline import run_acme_pipeline
from app.main import create_app
from app.models import AuditEvent, MigrationRecommendation
from app.models.enums import AuditAction, RecommendationStatus
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

API = "/api/v1"
PROJECT = "PROJ-ACME-001"
ARCHITECT = {"X-Role": "architect", "X-Actor": "alice@acme.test"}
ANALYST = {"X-Role": "analyst", "X-Actor": "bob@acme.test"}
VIEWER = {"X-Role": "viewer"}


@pytest.fixture()
def tx_session() -> Generator[Session, None, None]:
    """Session whose commits only release a SAVEPOINT of a rolled-back outer transaction."""
    connection = engine.connect()
    outer = connection.begin()
    session = Session(
        bind=connection,
        autoflush=False,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture()
def client(tx_session: Session) -> Generator[TestClient, None, None]:
    application = create_app()
    application.dependency_overrides[get_db] = lambda: tx_session
    yield TestClient(application)
    application.dependency_overrides.clear()


@pytest.fixture()
def loaded_client(client: TestClient, tx_session: Session) -> TestClient:
    """Client whose project is persisted (DB path)."""
    run_acme_pipeline(tx_session, persist=True, write_report=False)
    tx_session.commit()
    return client


@pytest.fixture()
def file_client(client: TestClient) -> Generator[TestClient, None, None]:
    """Client forced onto the Acme file path regardless of DB contents."""
    with patch("app.api.deps.project_in_db", return_value=False):
        yield client


# --- inventory + engine routes (file path) -------------------------------------------


def test_list_projects_includes_acme_file_project(file_client: TestClient) -> None:
    response = file_client.get(f"{API}/projects")
    assert response.status_code == 200
    projects = {p["external_id"]: p for p in response.json()}
    assert projects[PROJECT]["source"] == "acme_file"


def test_list_applications_file_path(file_client: TestClient) -> None:
    response = file_client.get(f"{API}/projects/{PROJECT}/applications")
    assert response.status_code == 200
    ids = {a["application_id"] for a in response.json()}
    assert {"APP-PAY-001", "APP-PORTAL-001"} <= ids


def test_unknown_project_is_404(file_client: TestClient) -> None:
    for suffix in ("applications", "analysis", "risk", "cost", "waves"):
        assert file_client.get(f"{API}/projects/PROJ-NOPE/{suffix}").status_code == 404


@pytest.mark.parametrize(
    ("suffix", "key"),
    [
        ("analysis", "assessments"),
        ("risk", "profiles"),
        ("cost", "estimates"),
        ("waves", "waves"),
    ],
)
def test_engine_routes_file_path(file_client: TestClient, suffix: str, key: str) -> None:
    response = file_client.get(f"{API}/projects/{PROJECT}/{suffix}")
    assert response.status_code == 200
    body = response.json()
    assert body["project_external_id"] == PROJECT
    assert body[key]


def test_cost_route_keeps_assumed_disclaimer(file_client: TestClient) -> None:
    body = file_client.get(f"{API}/projects/{PROJECT}/cost").json()
    assert "ASSUMED" in body["disclaimer"]


# --- recommend + auth (file path) ----------------------------------------------------


def test_recommend_requires_analyst_or_architect(file_client: TestClient) -> None:
    url = f"{API}/applications/APP-PAY-001/recommend"
    assert file_client.post(url).status_code == 403
    assert file_client.post(url, headers=VIEWER).status_code == 403
    assert file_client.post(url, headers={"X-Role": "root"}).status_code == 401


def test_recommend_file_path_not_persisted(file_client: TestClient) -> None:
    response = file_client.post(f"{API}/applications/APP-PAY-001/recommend", headers=ANALYST)
    assert response.status_code == 200
    body = response.json()
    assert body["persisted"] is False
    rec = body["recommendation"]
    assert rec["application_id"] == "APP-PAY-001"
    assert rec["status"] == "pending_approval"
    assert rec["citation_check"]["invented"] == []
    assert rec["trace"][0]["step"] == "classify"


def test_recommend_unknown_application_404(file_client: TestClient) -> None:
    response = file_client.post(f"{API}/applications/APP-NOPE-999/recommend", headers=ANALYST)
    assert response.status_code == 404


def test_audit_requires_analyst_or_architect(file_client: TestClient) -> None:
    assert file_client.get(f"{API}/audit").status_code == 403
    assert file_client.get(f"{API}/audit", headers=VIEWER).status_code == 403
    assert file_client.get(f"{API}/audit", headers=ANALYST).status_code == 200


def test_decision_routes_require_architect(file_client: TestClient) -> None:
    for verb in ("approve", "reject"):
        url = f"{API}/recommendations/REC-APP-PAY-001/{verb}"
        assert file_client.post(url).status_code == 403
        assert file_client.post(url, headers=ANALYST).status_code == 403


def test_decision_unknown_recommendation_404(file_client: TestClient) -> None:
    response = file_client.post(f"{API}/recommendations/REC-NOPE/approve", headers=ARCHITECT)
    assert response.status_code == 404


# --- DB path: persist → approve / reject → audit -------------------------------------


def test_db_path_applications_and_analysis(loaded_client: TestClient) -> None:
    apps = loaded_client.get(f"{API}/projects/{PROJECT}/applications").json()
    assert len(apps) >= 10
    projects = {p["external_id"]: p for p in loaded_client.get(f"{API}/projects").json()}
    assert projects[PROJECT]["source"] == "database"
    analysis = loaded_client.get(f"{API}/projects/{PROJECT}/analysis")
    assert analysis.status_code == 200
    assert analysis.json()["application_count"] == len(apps)


def test_recommend_persist_then_approve_flow(
    loaded_client: TestClient, tx_session: Session
) -> None:
    created = loaded_client.post(f"{API}/applications/APP-PAY-001/recommend", headers=ANALYST)
    assert created.status_code == 200
    body = created.json()
    assert body["persisted"] is True
    external_id = body["recommendation"]["external_id"]
    assert body["recommendation"]["status"] == "pending_approval"

    # analyst may not approve
    approve_url = f"{API}/recommendations/{external_id}/approve"
    assert loaded_client.post(approve_url, headers=ANALYST).status_code == 403

    approved = loaded_client.post(approve_url, headers=ARCHITECT, json={"reason": "looks good"})
    assert approved.status_code == 200
    decision = approved.json()
    assert decision["recommendation"]["status"] == "approved"
    assert decision["approval"]["decision"] == "approved"
    assert decision["approval"]["decided_by"] == "alice@acme.test"
    assert decision["approval"]["reason"] == "looks good"

    # decided recommendations cannot be re-decided
    assert loaded_client.post(approve_url, headers=ARCHITECT).status_code == 409
    reject_url = f"{API}/recommendations/{external_id}/reject"
    assert loaded_client.post(reject_url, headers=ARCHITECT).status_code == 409

    audit = loaded_client.get(f"{API}/audit", headers=ANALYST, params={"entity_id": external_id})
    assert audit.status_code == 200
    actions = {e["action"] for e in audit.json()}
    assert {"recommend", "approve"} <= actions
    approve_event = next(e for e in audit.json() if e["action"] == "approve")
    assert approve_event["actor"] == "alice@acme.test"
    assert approve_event["details_json"]["new_status"] == "approved"


def test_reject_flow_on_non_critical_app(loaded_client: TestClient) -> None:
    created = loaded_client.post(
        f"{API}/applications/APP-STALE-001/recommend", headers=ANALYST
    ).json()
    assert created["recommendation"]["status"] == "draft"
    external_id = created["recommendation"]["external_id"]
    response = loaded_client.post(
        f"{API}/recommendations/{external_id}/reject",
        headers=ARCHITECT,
        json={"reason": "retain for now"},
    )
    assert response.status_code == 200
    assert response.json()["recommendation"]["status"] == "rejected"
    assert response.json()["approval"]["decision"] == "rejected"


def test_recommend_twice_updates_open_recommendation(
    loaded_client: TestClient, tx_session: Session
) -> None:
    url = f"{API}/applications/APP-PAY-001/recommend"
    first = loaded_client.post(url, headers=ANALYST).json()["recommendation"]["external_id"]
    second = loaded_client.post(url, headers=ANALYST).json()["recommendation"]["external_id"]
    assert first == second
    count = tx_session.scalar(
        select(func.count())
        .select_from(MigrationRecommendation)
        .where(MigrationRecommendation.external_id == first)
    )
    assert count == 1


def test_recommend_after_decision_creates_new_row(loaded_client: TestClient) -> None:
    url = f"{API}/applications/APP-PAY-001/recommend"
    first = loaded_client.post(url, headers=ANALYST).json()["recommendation"]["external_id"]
    loaded_client.post(f"{API}/recommendations/{first}/approve", headers=ARCHITECT)
    second = loaded_client.post(url, headers=ANALYST).json()["recommendation"]["external_id"]
    assert second != first
    assert second.startswith(first)


def test_recommend_without_persist_skips_db_write(
    loaded_client: TestClient, tx_session: Session
) -> None:
    response = loaded_client.post(
        f"{API}/applications/APP-PAY-001/recommend",
        headers=ANALYST,
        json={"persist": False},
    )
    assert response.status_code == 200
    assert response.json()["persisted"] is False
    count = tx_session.scalar(
        select(func.count())
        .select_from(MigrationRecommendation)
        .where(MigrationRecommendation.external_id.like("REC-APP-PAY-001%"))
    )
    assert count == 0


# --- service-level checks (existing db_session fixture) ------------------------------


def test_service_blocks_non_architect_even_without_http(db_session: Session) -> None:
    with pytest.raises(PermissionDeniedError):
        approve_recommendation(db_session, "REC-ANY", role=Role.ANALYST, actor="bob")
    with pytest.raises(PermissionDeniedError):
        reject_recommendation(db_session, "REC-ANY", role=Role.VIEWER, actor="eve")


def test_service_persist_and_decide_writes_approval_and_audit(db_session: Session) -> None:
    run_acme_pipeline(db_session, persist=True, write_report=False)
    result = run_architect_for_app("APP-PAY-001", session=db_session)
    rec = persist_recommendation(db_session, result)
    assert rec.status == RecommendationStatus.PENDING_APPROVAL
    assert rec.evidence_ids == result.evidence_ids

    approved, approval = approve_recommendation(
        db_session, rec.external_id, role=Role.ARCHITECT, actor="alice", reason="ok"
    )
    assert approved.status == RecommendationStatus.APPROVED
    assert approval.recommendation_id == rec.id
    with pytest.raises(InvalidTransitionError):
        reject_recommendation(db_session, rec.external_id, role=Role.ARCHITECT, actor="alice")

    events = list_audit_events(db_session, entity_id=rec.external_id)
    assert {e.action for e in events} >= {AuditAction.RECOMMEND, AuditAction.APPROVE}
    total = db_session.scalar(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.entity_id == rec.external_id)
    )
    assert total == len(events)
