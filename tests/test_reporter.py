import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock
from oracle_tuner.reporter import Reporter
from oracle_tuner.checks.base import CheckResult, RootCause, Recommendation


def _fail_result():
    result = CheckResult(
        name="PGA Cache Hit Ratio", status="FAIL",
        metric_value=71.0, threshold=95.0, unit="%",
    )
    result.root_causes.append(RootCause(
        description="SQL spilling to disk",
        rows=[{"sql_id": "abc123", "expected_mb": 1200.0}],
    ))
    result.recommendations.append(Recommendation(
        priority=1, action="Review SQL_ID abc123", is_escalation=False,
    ))
    result.recommendations.append(Recommendation(
        priority=2,
        action="ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;",
        is_escalation=True,
        rollback="ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 2G SCOPE=BOTH;",
        is_dynamic=True,
    ))
    return result


def test_print_console_shows_fail_and_db_name(capsys):
    reporter = Reporter(db_name="TESTDB", run_at=datetime(2026, 6, 16, 11, 45, 1))
    reporter.add_result(_fail_result())
    with patch.object(reporter, "save_html", return_value=Path("reports/test.html")):
        reporter.print_console()
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "PGA Cache Hit Ratio" in out
    assert "71.0%" in out
    assert "[ESCALATION]" in out
    assert "TESTDB" in out
    assert "Review SQL_ID abc123" in out


def test_print_console_summary_counts(capsys):
    reporter = Reporter(db_name="TESTDB", run_at=datetime(2026, 6, 16, 11, 45, 1))
    reporter.add_result(_fail_result())
    reporter.add_result(CheckResult(
        name="Buffer Cache Hit Ratio", status="PASS",
        metric_value=92.0, threshold=90.0, unit="%",
    ))
    with patch.object(reporter, "save_html", return_value=Path("reports/test.html")):
        reporter.print_console()
    out = capsys.readouterr().out
    assert "2 checks run" in out
    assert "1 FAILED" in out
    assert "1 PASSED" in out


def test_save_html_creates_timestamped_file(tmp_path):
    mock_template = MagicMock()
    mock_template.render.return_value = "<html>TESTDB 1 check</html>"
    mock_env = MagicMock()
    mock_env.get_template.return_value = mock_template

    with patch("oracle_tuner.reporter.Environment", return_value=mock_env):
        with patch("oracle_tuner.reporter.REPORTS_DIR", tmp_path / "reports"):
            reporter = Reporter(db_name="TESTDB", run_at=datetime(2026, 6, 16, 11, 45, 1))
            reporter.add_result(_fail_result())
            path = reporter.save_html()

    assert path.exists()
    assert "2026-06-16" in path.name
    assert "TESTDB" in path.name
    assert path.suffix == ".html"
