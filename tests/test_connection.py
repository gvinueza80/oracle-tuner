import pytest
from unittest.mock import patch, MagicMock
from oracle_tuner.connection import get_connection


def test_get_connection_uses_env_vars(monkeypatch):
    monkeypatch.setenv("DB_HOST", "myhost")
    monkeypatch.setenv("DB_PORT", "1521")
    monkeypatch.setenv("DB_SERVICE", "TESTDB")
    monkeypatch.setenv("DB_USER", "sys")
    monkeypatch.setenv("DB_PASSWORD", "secret")

    mock_conn = MagicMock()
    with patch("oracledb.connect", return_value=mock_conn) as mock_connect:
        with patch("oracle_tuner.connection.load_dotenv"):
            conn = get_connection()

    assert conn is mock_conn
    mock_connect.assert_called_once_with(
        user="sys",
        password="secret",
        dsn="myhost:1521/TESTDB",
    )


def test_get_connection_raises_on_missing_env(monkeypatch):
    for key in ("DB_HOST", "DB_PORT", "DB_SERVICE", "DB_USER", "DB_PASSWORD"):
        monkeypatch.delenv(key, raising=False)

    with patch("oracle_tuner.connection.load_dotenv"):
        with pytest.raises(KeyError):
            get_connection()
