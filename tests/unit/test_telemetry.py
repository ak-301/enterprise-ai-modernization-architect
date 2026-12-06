"""Stage 16 telemetry helpers."""

from __future__ import annotations

from app.observability.telemetry import new_agent_run_id, tool_span


def test_new_agent_run_id_prefix() -> None:
    assert new_agent_run_id().startswith("run-")


def test_tool_span_records_duration() -> None:
    with tool_span("demo_tool", agent_run_id="run-test") as payload:
        payload["evidence_ids"] = ["DOC-SEC-014#1"]
    assert payload["status"] == "ok"
    assert payload["duration_ms"] >= 0
