"""CLI: python -m app.cost [--from-db] [--persist] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.cost.pipeline import (
    cost_summary,
    estimate_acme_costs,
    estimate_project_costs_from_db,
    persist_cost_estimates,
    write_cost_report,
)
from app.database.session import SessionLocal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ASSUMED low/base/high cost engine (Stage 9)."
    )
    parser.add_argument(
        "--from-db",
        action="store_true",
        help="Estimate costs for applications loaded in PostgreSQL.",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Write estimates into cost_estimates (requires --from-db).",
    )
    parser.add_argument(
        "--project-id",
        default="PROJ-ACME-001",
        help="Project external_id when using --from-db.",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Skip writing data/processed/acme/cost_report.json.",
    )
    args = parser.parse_args(argv)

    if args.persist and not args.from_db:
        print("--persist requires --from-db", file=sys.stderr)
        return 2

    session = None
    try:
        if args.from_db:
            session = SessionLocal()
            report = estimate_project_costs_from_db(session, args.project_id)
            if args.persist:
                stored = persist_cost_estimates(session, report)
                session.commit()
            else:
                stored = 0
        else:
            report = estimate_acme_costs()
            stored = 0

        if not args.no_report:
            write_cost_report(report)

        payload = cost_summary(report)
        payload["persisted_estimates"] = stored
        print(json.dumps(payload, indent=2))
        return 0
    except Exception as exc:
        if session is not None:
            session.rollback()
        print(f"cost failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
