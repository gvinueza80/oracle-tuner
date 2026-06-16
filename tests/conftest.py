import pytest
from unittest.mock import MagicMock, Mock


@pytest.fixture
def thresholds():
    return {
        "memory": {
            "pga_cache_hit_ratio_min": 95.0,
            "buffer_cache_hit_ratio_min": 90.0,
            "top_n_sql": 10,
            "top_n_segments": 10,
        },
        "escalation": {
            "os_reserved_gb": 6,
            "sga_pga_ratio": 0.70,
        },
    }


@pytest.fixture
def mock_conn():
    return MagicMock()


def make_cursor(fetchone=None, fetchall=None, description=None):
    """Return a MagicMock that behaves as a context-manager cursor."""
    cursor = MagicMock()
    cursor.__enter__ = Mock(return_value=cursor)
    cursor.__exit__ = Mock(return_value=False)
    if fetchone is not None:
        cursor.fetchone = Mock(return_value=fetchone)
    if fetchall is not None:
        cursor.fetchall = Mock(return_value=fetchall)
    if description is not None:
        cursor.description = [(col,) + (None,) * 6 for col in description]
    return cursor
