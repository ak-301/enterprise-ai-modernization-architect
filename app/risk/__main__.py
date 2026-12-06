"""CLI: python -m app.risk [--from-db] [--persist] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.database.session import SessionLocal
from app.risk.pipeline import (
    assess_acme_risks,
    assess_project_risks_from_db,
    persist_risk_findings,
    risk_summary,
    write_risk_report,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic multi-dimension risk engine (Stage 8)."
    )
    parser.add_argument(
        "--from-db",
        action="store_true",
        help="Assess applications loaded in PostgreSQL.",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Write findings into the risks table (requires --from-db).",
    )
    parser.add_argument(
        "--project-id",
        default="PROJ-ACME-001",
        help="Project external_id when using --from-db.",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Skip writing data/processed/acme/risk_report.json.",
    )
    args = parser.parse_args(argv)

    if args.persist and not args.from_db:
        print("--persist requires --from-db", file=sys.stderr)
        return 2

    session = None
    try:
        if args.from_db:
            session = SessionLocal()
            report = assess_project_risks_from_db(session, args.project_id)
            if args.persist:
                stored = persist_risk_findings(session, report)
                session.commit()
            else:
                stored = 0
        else:
            report = assess_acme_risks()
            stored = 0

        if not args.no_report:
            write_risk_report(report)

        payload = risk_summary(report)
        payload["persisted_findings"] = stored
        print(json.dumps(payload, indent=2))
        return 0
    except Exception as exc:
        if session is not None:
            session.rollback()
        print(f"risk failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
