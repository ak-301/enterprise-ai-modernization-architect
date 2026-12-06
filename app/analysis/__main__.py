"""CLI: python -m app.analysis [--from-db] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.analysis.pipeline import (
    analysis_summary,
    analyze_acme_portfolio,
    analyze_project_from_db,
    write_analysis_report,
)
from app.database.session import SessionLocal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic modernization scoring + 6R candidates (Stage 7)."
    )
    parser.add_argument(
        "--from-db",
        action="store_true",
        help="Analyze applications loaded in PostgreSQL.",
    )
    parser.add_argument(
        "--project-id",
        default="PROJ-ACME-001",
        help="Project external_id when using --from-db.",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Skip writing data/processed/acme/modernization_analysis.json.",
    )
    args = parser.parse_args(argv)

    session = None
    try:
        if args.from_db:
            session = SessionLocal()
            analysis = analyze_project_from_db(session, args.project_id)
        else:
            analysis = analyze_acme_portfolio()
        if not args.no_report:
            write_analysis_report(analysis)
        print(json.dumps(analysis_summary(analysis), indent=2))
        return 0
    except Exception as exc:
        print(f"analysis failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
