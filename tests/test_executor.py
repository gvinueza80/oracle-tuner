import pytest
from unittest.mock import MagicMock, Mock
from oracle_tuner.executor import Executor
from oracle_tuner.checks.base import Recommendation


def _rec(action, is_dynamic=True, is_escalation=True, rollback=None):
    return Recommendation(
        priority=1,
        action=action,
        is_escalation=is_escalation,
        rollback=rollback,
        is_dynamic=is_dynamic,
    )


def test_dry_run_does_not_execute(mock_conn):
    executor = Executor(connection=mock_conn, dry_run=True)
    result = executor.apply(_rec("ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;"))
    assert result is False
    mock_conn.cursor.assert_not_called()


def test_apply_executes_allowed_param(mock_conn):
    cursor = MagicMock()
    cursor.__enter__ = Mock(return_value=cursor)
    cursor.__exit__ = Mock(return_value=False)
    mock_conn.cursor.return_value = cursor

    executor = Executor(connection=mock_conn, dry_run=False)
    result = executor.apply(_rec("ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;"))

    assert result is True
    assert len(executor.applied) == 1
    mock_conn.commit.assert_called_once()


def test_apply_executes_sga_target(mock_conn):
    cursor = MagicMock()
    cursor.__enter__ = Mock(return_value=cursor)
    cursor.__exit__ = Mock(return_value=False)
    mock_conn.cursor.return_value = cursor

    executor = Executor(connection=mock_conn, dry_run=False)
    result = executor.apply(_rec("ALTER SYSTEM SET SGA_TARGET = 29G SCOPE=BOTH;"))

    assert result is True


def test_apply_rejects_non_dynamic(mock_conn):
    executor = Executor(connection=mock_conn, dry_run=False)
    result = executor.apply(_rec(
        "ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;",
        is_dynamic=False,
    ))
    assert result is False
    mock_conn.cursor.assert_not_called()


def test_apply_rejects_unknown_param(mock_conn):
    executor = Executor(connection=mock_conn, dry_run=False)
    result = executor.apply(_rec("ALTER SYSTEM SET UNKNOWN_PARAM = 1 SCOPE=BOTH;"))
    assert result is False
    mock_conn.cursor.assert_not_called()


def test_extract_param_name():
    executor = Executor(connection=MagicMock(), dry_run=True)
    assert executor._extract_param_name(
        "ALTER SYSTEM SET SGA_TARGET = 29G SCOPE=BOTH;"
    ) == "SGA_TARGET"
    assert executor._extract_param_name(
        "ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;"
    ) == "PGA_AGGREGATE_TARGET"
    assert executor._extract_param_name("INVALID SQL") == ""
