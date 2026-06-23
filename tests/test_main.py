import pytest
from unittest.mock import patch, MagicMock
from oracle_tuner.main import main
from oracle_tuner.checks.base import CheckResult


def _thresholds():
    return {
        "memory": {
            "pga_cache_hit_ratio_min": 95.0,
            "buffer_cache_hit_ratio_min": 90.0,
            "top_n_sql": 10,
            "top_n_segments": 10,
        },
        "escalation": {"os_reserved_gb": 6, "sga_pga_ratio": 0.70},
    }


def _pass_result(name):
    return CheckResult(name=name, status="PASS", metric_value=97.0, threshold=95.0, unit="%")


def test_main_returns_1_on_connection_error():
    import oracledb
    with patch("oracle_tuner.main.load_thresholds", return_value=_thresholds()):
        with patch("oracle_tuner.main.get_connection", side_effect=oracledb.DatabaseError("bad")):
            result = main(["--check", "memory"])
    assert result == 1


def test_main_returns_0_on_success():
    mock_conn = MagicMock()
    db_cursor = MagicMock()
    db_cursor.__enter__ = lambda s: db_cursor
    db_cursor.__exit__ = MagicMock(return_value=False)
    db_cursor.fetchone.return_value = ("TESTDB",)
    mock_conn.cursor.return_value = db_cursor

    mock_check = MagicMock()
    mock_check.run.return_value = [_pass_result("PGA Cache Hit Ratio")]

    mock_reporter = MagicMock()

    with patch("oracle_tuner.main.load_thresholds", return_value=_thresholds()):
        with patch("oracle_tuner.main.get_connection", return_value=mock_conn):
            with patch("oracle_tuner.main.MemoryCheck", return_value=mock_check):
                with patch("oracle_tuner.main.Reporter", return_value=mock_reporter):
                    with patch("oracle_tuner.main.MemoryAdvisor"):
                        result = main(["--check", "memory"])

    assert result == 0
    mock_reporter.print_console.assert_called_once()


def test_main_dry_run_does_not_call_executor_apply():
    mock_conn = MagicMock()
    db_cursor = MagicMock()
    db_cursor.__enter__ = lambda s: db_cursor
    db_cursor.__exit__ = MagicMock(return_value=False)
    db_cursor.fetchone.return_value = ("TESTDB",)
    mock_conn.cursor.return_value = db_cursor

    fail_result = CheckResult(
        name="PGA Cache Hit Ratio", status="FAIL",
        metric_value=71.0, threshold=95.0, unit="%",
    )
    mock_check = MagicMock()
    mock_check.run.return_value = [fail_result]

    mock_advisor = MagicMock()
    mock_advisor.advise.return_value = fail_result

    mock_executor = MagicMock()
    mock_reporter = MagicMock()

    with patch("oracle_tuner.main.load_thresholds", return_value=_thresholds()):
        with patch("oracle_tuner.main.get_connection", return_value=mock_conn):
            with patch("oracle_tuner.main.MemoryCheck", return_value=mock_check):
                with patch("oracle_tuner.main.MemoryAdvisor", return_value=mock_advisor):
                    with patch("oracle_tuner.main.Executor", return_value=mock_executor):
                        with patch("oracle_tuner.main.Reporter", return_value=mock_reporter):
                            main(["--check", "memory"])

    mock_executor.apply.assert_not_called()
