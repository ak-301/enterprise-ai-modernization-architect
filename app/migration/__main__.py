"""CLI: python -m app.migration [--from-db] [--persist] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.database.session import SessionLocal
from app.migration.pipeline import (
    persist_wave_plan,
    plan_acme_waves,
    plan_project_waves_from_db,
    wave_summary,
    write_wave_report,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic migration wave planner (Stage 10)."
    )
    parser.add_argument("--from-db", action="store_true")
    parser.add_argument("--persist", action="store_true")
    parser.add_argument("--project-id", default="PROJ-ACME-001")
    parser.add_argument("--no-report", action="store_true")
    args = parser.parse_args(argv)

    if args.persist and not args.from_db:
        print("--persist requires --from-db", file=sys.stderr)
        return 2

    session = None
    try:
        if args.from_db:
            session = SessionLocal()
            plan = plan_project_waves_from_db(session, args.project_id)
            stored = persist_wave_plan(session, plan) if args.persist else 0
            if args.persist:
                session.commit()
        else:
            plan = plan_acme_waves()
            stored = 0
        if not args.no_report:
            write_wave_report(plan)
        payload = wave_summary(plan)
        payload["persisted_memberships"] = stored
        print(json.dumps(payload, indent=2))
        return 0
    except Exception as exc:
        if session is not None:
            session.rollback()
        print(f"migration failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
