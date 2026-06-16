import logging
from pathlib import Path
from oracle_tuner.logger import get_logger


def test_get_logger_returns_logger():
    logger = get_logger("test.module")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "test.module"


def test_get_logger_creates_logs_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Reset any cached logger handlers
    logging.getLogger("test.scaffold").handlers.clear()
    get_logger("test.scaffold")
    assert (tmp_path / "logs").is_dir()


def test_get_logger_idempotent():
    logger1 = get_logger("test.idem")
    logger2 = get_logger("test.idem")
    assert logger1 is logger2
    # Should not add duplicate handlers on second call
    handler_count = len(logger1.handlers)
    get_logger("test.idem")
    assert len(logger1.handlers) == handler_count
