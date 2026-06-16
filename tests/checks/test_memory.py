import pytest
from unittest.mock import MagicMock
from oracle_tuner.checks.memory import MemoryCheck
from tests.conftest import make_cursor


def test_pga_check_fails_below_threshold(thresholds):
    cursor = make_cursor(fetchone=(71.0,))
    conn = MagicMock()
    conn.cursor.return_value = cursor

    check = MemoryCheck(conn, thresholds)
    result = check._check_pga_hit_ratio()

    assert result.status == "FAIL"
    assert result.metric_value == 71.0
    assert result.threshold == 95.0
    assert result.name == "PGA Cache Hit Ratio"
    assert result.unit == "%"


def test_pga_check_passes_above_threshold(thresholds):
    cursor = make_cursor(fetchone=(96.5,))
    conn = MagicMock()
    conn.cursor.return_value = cursor

    check = MemoryCheck(conn, thresholds)
    result = check._check_pga_hit_ratio()

    assert result.status == "PASS"
    assert result.metric_value == 96.5


def test_buffer_cache_check_fails_below_threshold(thresholds):
    cursor = make_cursor(fetchone=(85.0,))
    conn = MagicMock()
    conn.cursor.return_value = cursor

    check = MemoryCheck(conn, thresholds)
    result = check._check_buffer_cache_hit_ratio()

    assert result.status == "FAIL"
    assert result.metric_value == 85.0
    assert result.threshold == 90.0
    assert result.name == "Buffer Cache Hit Ratio"


def test_buffer_cache_check_passes_above_threshold(thresholds):
    cursor = make_cursor(fetchone=(93.2,))
    conn = MagicMock()
    conn.cursor.return_value = cursor

    check = MemoryCheck(conn, thresholds)
    result = check._check_buffer_cache_hit_ratio()

    assert result.status == "PASS"
    assert result.metric_value == 93.2


def test_run_returns_two_results(thresholds):
    cursors = [make_cursor(fetchone=(71.0,)), make_cursor(fetchone=(85.0,))]
    idx = [0]

    conn = MagicMock()

    def next_cursor():
        c = cursors[idx[0]]
        idx[0] += 1
        return c

    conn.cursor.side_effect = next_cursor

    results = MemoryCheck(conn, thresholds).run()

    assert len(results) == 2
    assert results[0].name == "PGA Cache Hit Ratio"
    assert results[1].name == "Buffer Cache Hit Ratio"
