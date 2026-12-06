"""CLI: python -m app.evaluation."""

from __future__ import annotations

import json
import sys

from app.evaluation.runner import run_evaluation, write_evaluation_report


def main() -> int:
    report = run_evaluation()
    path = write_evaluation_report(report)
    print(json.dumps(report.to_dict(), indent=2))
    print(f"wrote {path}", file=sys.stderr)
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
