"""CLI: python -m app.agents --application-id APP-PAY-001 [--from-db] [--persist] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.agents.models import ApplicationNotFoundError
from app.agents.pipeline import (
    persist_recommendation,
    recommendation_summary,
    run_architect_for_app,
    write_recommendation_report,
)
from app.database.session import SessionLocal
from app.tools.portfolio import DEFAULT_PROJECT_ID


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Modernization architect agent — stub synthesizer (Stage 11)."
    )
    parser.add_argument("--application-id", required=True)
    parser.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    parser.add_argument("--from-db", action="store_true")
    parser.add_argument("--persist", action="store_true")
    parser.add_argument("--no-report", action="store_true")
    args = parser.parse_args(argv)

    if args.persist and not args.from_db:
        print("--persist requires --from-db", file=sys.stderr)
        return 2

    session = None
    try:
        if args.from_db:
            session = SessionLocal()
        result = run_architect_for_app(
            args.application_id,
            session=session,
            project_id=args.project_id,
        )
        persisted = False
        if args.persist and session is not None:
            persist_recommendation(session, result)
            session.commit()
            persisted = True
        if not args.no_report:
            write_recommendation_report(result)
        payload = recommendation_summary(result)
        payload["persisted"] = persisted
        print(json.dumps(payload, indent=2))
        return 0
    except ApplicationNotFoundError as exc:
        print(f"agent failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        if session is not None:
            session.rollback()
        print(f"agent failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
