"""CLI: python -m app.rag ingest|query [--from-db] [--no-report]."""

from __future__ import annotations

import argparse
import json
import sys

from app.database.session import SessionLocal
from app.rag.pipeline import ingest_and_summarize, rag_demo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Acme knowledge base / RAG (Stage 6)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ingest_p = sub.add_parser("ingest", help="Chunk, embed, and store Acme documents.")
    ingest_p.add_argument("--no-report", action="store_true")

    query_p = sub.add_parser("query", help="Retrieve grounded evidence for a question.")
    query_p.add_argument("text", help="Natural-language query")
    query_p.add_argument(
        "--from-db",
        action="store_true",
        help="Retrieve from Postgres (requires prior ingest).",
    )
    query_p.add_argument("--top-k", type=int, default=3)

    args = parser.parse_args(argv)
    session = None
    try:
        if args.command == "ingest":
            session = SessionLocal()
            result = ingest_and_summarize(
                session,
                write_report=not args.no_report,
            )
            session.commit()
            print(json.dumps(result.to_dict(), indent=2))
            return 0

        if args.command == "query":
            if args.from_db:
                session = SessionLocal()
                payload = rag_demo(args.text, session=session)
            else:
                payload = rag_demo(args.text, session=None)
            print(json.dumps(payload, indent=2))
            return 0

        return 1
    except Exception as exc:
        if session is not None:
            session.rollback()
        print(f"rag failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
