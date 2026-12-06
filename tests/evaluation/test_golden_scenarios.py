"""Stage 14 golden scenarios — assert measured evaluation passes."""

from __future__ import annotations

from app.evaluation.runner import run_evaluation, write_evaluation_report


def test_golden_evaluation_has_at_least_20_scenarios() -> None:
    report = run_evaluation()
    assert report.total >= 20
    failed = [r for r in report.results if not r.passed]
    assert not failed, f"Failed scenarios: {[r.to_dict() for r in failed]}"
    path = write_evaluation_report(report)
    assert path.exists()
