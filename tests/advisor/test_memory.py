import pytest
from unittest.mock import MagicMock
from oracle_tuner.advisor.memory import MemoryAdvisor
from oracle_tuner.checks.base import CheckResult
from tests.conftest import make_cursor


def _fail_result(name, value, threshold):
    return CheckResult(
        name=name, status="FAIL",
        metric_value=value, threshold=threshold, unit="%",
    )


def _pass_result(name, value, threshold):
    return CheckResult(
        name=name, status="PASS",
        metric_value=value, threshold=threshold, unit="%",
    )


# --- PGA tests ---

def _pga_advisor_conn(workarea_rows, tempseg_rows, total_ram_bytes=47 * 1024 ** 3):
    """Build a mock connection that returns the three PGA advisor queries in order."""
    workarea_cursor = make_cursor(
        fetchall=workarea_rows,
        description=["sql_id", "operation_type", "expected_mb", "disk_passes"],
    )
    tempseg_cursor = make_cursor(
        fetchall=tempseg_rows,
        description=["username", "segtype", "size_mb", "sql_id"],
    )
    ram_cursor = make_cursor(fetchone=(total_ram_bytes,))
    cursors = [workarea_cursor, tempseg_cursor, ram_cursor]
    idx = [0]

    conn = MagicMock()
    def next_cursor():
        c = cursors[idx[0]]
        idx[0] += 1
        return c
    conn.cursor.side_effect = next_cursor
    return conn


def test_advise_pga_adds_workarea_root_cause(thresholds):
    conn = _pga_advisor_conn(
        workarea_rows=[("abc123", "SORT", 1200.0, 3)],
        tempseg_rows=[],
    )
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("PGA Cache Hit Ratio", 71.0, 95.0))

    assert any("spilling" in rc.description.lower() for rc in result.root_causes)
    assert result.root_causes[0].rows[0]["sql_id"] == "abc123"


def test_advise_pga_adds_tempseg_root_cause(thresholds):
    conn = _pga_advisor_conn(
        workarea_rows=[],
        tempseg_rows=[("HR", "SORT", 500.0, "xyz")],
    )
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("PGA Cache Hit Ratio", 71.0, 95.0))

    assert any("temp" in rc.description.lower() for rc in result.root_causes)


def test_advise_pga_escalation_is_last_and_marked(thresholds):
    conn = _pga_advisor_conn(workarea_rows=[], tempseg_rows=[])
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("PGA Cache Hit Ratio", 71.0, 95.0))

    escalations = [r for r in result.recommendations if r.is_escalation]
    assert len(escalations) == 1
    assert "PGA_AGGREGATE_TARGET" in escalations[0].action
    assert escalations[0].is_dynamic is True
    assert escalations[0].rollback is not None
    assert escalations[0].priority == max(r.priority for r in result.recommendations)


def test_advise_pga_workarea_recs_before_escalation(thresholds):
    conn = _pga_advisor_conn(
        workarea_rows=[("abc", "SORT", 1200.0, 3), ("def", "HASH JOIN", 800.0, 2)],
        tempseg_rows=[],
    )
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("PGA Cache Hit Ratio", 71.0, 95.0))

    non_escalation = [r for r in result.recommendations if not r.is_escalation]
    escalation = [r for r in result.recommendations if r.is_escalation]
    assert len(non_escalation) == 2
    assert all(r.priority < escalation[0].priority for r in non_escalation)


def test_advise_returns_unchanged_on_pass(thresholds):
    conn = MagicMock()
    advisor = MemoryAdvisor(conn, thresholds)
    result = _pass_result("PGA Cache Hit Ratio", 97.0, 95.0)
    advised = advisor.advise(result)
    assert advised is result
    assert len(advised.root_causes) == 0
    conn.cursor.assert_not_called()


def test_calc_optimal_pga(thresholds):
    ram_cursor = make_cursor(fetchone=(47 * 1024 ** 3,))
    conn = MagicMock()
    conn.cursor.return_value = ram_cursor
    advisor = MemoryAdvisor(conn, thresholds)
    # (47 - 6) * (1 - 0.70) = 41 * 0.30 = 12.3 -> round = 12
    assert advisor._calc_optimal_pga() == 12


# --- Buffer Cache tests ---

def _bc_advisor_conn(segment_rows, sql_rows, total_ram_bytes=47 * 1024 ** 3):
    """Mock connection for Buffer Cache advisor queries."""
    segment_cursor = make_cursor(
        fetchall=segment_rows,
        description=["owner", "object_name", "object_type", "physical_reads"],
    )
    sql_cursor = make_cursor(
        fetchall=sql_rows,
        description=["sql_id", "disk_reads", "executions", "reads_per_exec", "sql_text"],
    )
    ram_cursor = make_cursor(fetchone=(total_ram_bytes,))
    cursors = [segment_cursor, sql_cursor, ram_cursor]
    idx = [0]

    conn = MagicMock()
    def next_cursor():
        c = cursors[idx[0]]
        idx[0] += 1
        return c
    conn.cursor.side_effect = next_cursor
    return conn


def test_advise_bc_adds_segment_root_cause(thresholds):
    conn = _bc_advisor_conn(
        segment_rows=[("HR", "EMPLOYEES", "TABLE", 48200)],
        sql_rows=[],
    )
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("Buffer Cache Hit Ratio", 85.0, 90.0))

    assert any("physical reads" in rc.description.lower() for rc in result.root_causes)
    assert result.root_causes[0].rows[0]["object_name"] == "EMPLOYEES"


def test_advise_bc_adds_sql_root_cause(thresholds):
    conn = _bc_advisor_conn(
        segment_rows=[],
        sql_rows=[("p2nm44", 120000, 5, 24000.0, "SELECT * FROM sales")],
    )
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("Buffer Cache Hit Ratio", 85.0, 90.0))

    assert any("disk reads" in rc.description.lower() for rc in result.root_causes)


def test_advise_bc_escalation_is_sga_target(thresholds):
    conn = _bc_advisor_conn(segment_rows=[], sql_rows=[])
    advisor = MemoryAdvisor(conn, thresholds)
    result = advisor.advise(_fail_result("Buffer Cache Hit Ratio", 85.0, 90.0))

    escalations = [r for r in result.recommendations if r.is_escalation]
    assert len(escalations) == 1
    assert "SGA_TARGET" in escalations[0].action
    assert escalations[0].is_dynamic is True
    assert escalations[0].rollback is not None


def test_calc_optimal_sga(thresholds):
    ram_cursor = make_cursor(fetchone=(47 * 1024 ** 3,))
    conn = MagicMock()
    conn.cursor.return_value = ram_cursor
    advisor = MemoryAdvisor(conn, thresholds)
    # (47 - 6) * 0.70 = 41 * 0.70 = 28.7 -> round = 29
    assert advisor._calc_optimal_sga() == 29
