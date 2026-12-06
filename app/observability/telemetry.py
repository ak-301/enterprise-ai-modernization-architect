"""Stage 16 — agent/tool telemetry helpers (structlog fields).

OpenTelemetry export remains optional via AIMA_OTEL_ENABLED; this module
emits structured log events that interviews can explain without a collector.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.observability.logging import get_logger

logger = get_logger(__name__)


def new_agent_run_id() -> str:
    return f"run-{uuid.uuid4().hex[:12]}"


@contextmanager
def tool_span(
    tool_name: str,
    *,
    agent_run_id: str | None = None,
    **fields: Any,
) -> Iterator[dict[str, Any]]:
    """Time a tool call and emit structured start/end logs."""
    started = time.perf_counter()
    payload: dict[str, Any] = {
        "tool_name": tool_name,
        "agent_run_id": agent_run_id,
        **fields,
    }
    logger.info("tool_call_start", **{k: v for k, v in payload.items() if v is not None})
    try:
        yield payload
        payload["status"] = "ok"
    except Exception as exc:
        payload["status"] = "error"
        payload["error"] = str(exc)
        raise
    finally:
        payload["duration_ms"] = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "tool_call_end",
            **{k: v for k, v in payload.items() if v is not None},
        )


def log_agent_run(
    *,
    agent_run_id: str,
    application_id: str,
    steps: list[str],
    evidence_ids: list[str] | None = None,
    status: str = "ok",
    duration_ms: float | None = None,
) -> None:
    logger.info(
        "agent_run",
        agent_run_id=agent_run_id,
        application_id=application_id,
        steps=steps,
        evidence_ids=evidence_ids or [],
        status=status,
        duration_ms=duration_ms,
    )
