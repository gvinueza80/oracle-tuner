# Oracle Tuner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI that connects to Oracle 19c, diagnoses PGA and Buffer Cache ratio issues by finding root causes first, and recommends (or optionally applies) targeted fixes.

**Architecture:** A linear pipeline — Connect → Run Checks → Diagnose Root Causes → Recommend Fixes → Report → (Optionally Apply). Each component is a focused module. The advisor queries V$ views to identify root causes before ever suggesting memory parameter changes. Memory changes are labeled `[ESCALATION]` and only applied when `--apply` is explicitly passed.

**Tech Stack:** Python 3.11+, python-oracledb 2.x, python-dotenv, pyyaml, jinja2, tabulate, pytest

---

## File Map

| File | Purpose |
|---|---|
| `oracle_tuner/__init__.py` | Empty package marker |
| `oracle_tuner/connection.py` | Oracle connection via python-oracledb + .env |
| `oracle_tuner/logger.py` | Structured file + stderr logging |
| `oracle_tuner/checks/__init__.py` | Empty package marker |
| `oracle_tuner/checks/base.py` | `CheckResult`, `RootCause`, `Recommendation` dataclasses + `BaseCheck` ABC |
| `oracle_tuner/checks/memory.py` | `MemoryCheck` — queries PGA hit ratio and Buffer Cache hit ratio |
| `oracle_tuner/advisor/__init__.py` | Empty package marker |
| `oracle_tuner/advisor/memory.py` | `MemoryAdvisor` — root cause queries + escalation calculation |
| `oracle_tuner/executor.py` | `Executor` — safely applies allowed dynamic `ALTER SYSTEM` statements |
| `oracle_tuner/reporter.py` | `Reporter` — console output + HTML report |
| `oracle_tuner/templates/report.html.j2` | Jinja2 HTML report template |
| `oracle_tuner/main.py` | CLI entry point (argparse) |
| `config/thresholds.yaml` | Configurable thresholds and escalation parameters |
| `tests/conftest.py` | Shared fixtures and cursor mock helper |
| `tests/test_connection.py` | Connection tests |
| `tests/checks/test_memory.py` | MemoryCheck unit tests |
| `tests/advisor/test_memory.py` | MemoryAdvisor unit tests |
| `tests/test_executor.py` | Executor unit tests |
| `tests/test_reporter.py` | Reporter unit tests |
| `requirements.txt` | Runtime dependencies |
| `requirements-dev.txt` | Dev/test dependencies |
| `pytest.ini` | Pytest configuration |
| `.env.example` | Connection config template |
| `.gitignore` | Exclude .env, logs/, reports/, __pycache__ |
| `README.md` | Setup, usage, examples |
| `CHANGELOG.md` | Release history |
| `docs/checks/memory.md` | Memory check deep-dive documentation |

---

## Task 1: Project Scaffold

**Files:**
- Create: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `pytest.ini`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `config/thresholds.yaml`
- Create: `oracle_tuner/__init__.py`
- Create: `oracle_tuner/checks/__init__.py`
- Create: `oracle_tuner/advisor/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/checks/__init__.py`
- Create: `tests/advisor/__init__.py`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p oracle_tuner/checks oracle_tuner/advisor oracle_tuner/templates
mkdir -p config tests/checks tests/advisor logs reports
mkdir -p docs/checks docs/superpowers/specs docs/superpowers/plans
```

- [ ] **Step 2: Write `requirements.txt`**

```
python-oracledb>=2.0
python-dotenv>=1.0
pyyaml>=6.0
jinja2>=3.1
tabulate>=0.9
```

- [ ] **Step 3: Write `requirements-dev.txt`**

```
-r requirements.txt
pytest>=7.4
pytest-mock>=3.12
```

- [ ] **Step 4: Write `pytest.ini`**

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_functions = test_*
```

- [ ] **Step 5: Write `.env.example`**

```
DB_HOST=localhost
DB_PORT=1521
DB_SERVICE=CONBI16
DB_USER=system
DB_PASSWORD=change_me
```

- [ ] **Step 6: Write `.gitignore`**

```
.env
logs/
reports/
__pycache__/
*.pyc
.pytest_cache/
*.egg-info/
dist/
build/
```

- [ ] **Step 7: Write `config/thresholds.yaml`**

```yaml
memory:
  pga_cache_hit_ratio_min: 95.0      # percent — alert threshold
  buffer_cache_hit_ratio_min: 90.0   # percent — alert threshold
  top_n_sql: 10                      # top N SQL statements to surface
  top_n_segments: 10                 # top N segments to surface

escalation:
  os_reserved_gb: 6                  # GB reserved for the OS
  sga_pga_ratio: 0.70                # SGA gets 70%, PGA gets 30% of oracle_total
```

- [ ] **Step 8: Create empty `__init__.py` files**

```bash
touch oracle_tuner/__init__.py
touch oracle_tuner/checks/__init__.py
touch oracle_tuner/advisor/__init__.py
touch tests/__init__.py
touch tests/checks/__init__.py
touch tests/advisor/__init__.py
```

- [ ] **Step 9: Install dev dependencies**

```bash
pip install -r requirements-dev.txt
```

Expected: packages install without errors.

- [ ] **Step 10: Commit**

```bash
git add requirements.txt requirements-dev.txt pytest.ini .env.example .gitignore config/ oracle_tuner/__init__.py oracle_tuner/checks/__init__.py oracle_tuner/advisor/__init__.py tests/__init__.py tests/checks/__init__.py tests/advisor/__init__.py
git commit -m "chore: project scaffold — deps, config, directory structure"
```

---

## Task 2: Logger

**Files:**
- Create: `oracle_tuner/logger.py`
- Create: `tests/test_logger.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_logger.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_logger.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.logger'`

- [ ] **Step 3: Write `oracle_tuner/logger.py`**

```python
import logging
import sys
from pathlib import Path


def get_logger(name: str) -> logging.Logger:
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    fh = logging.FileHandler(logs_dir / "oracle_tuner.log")
    fh.setLevel(logging.DEBUG)

    ch = logging.StreamHandler(sys.stderr)
    ch.setLevel(logging.WARNING)

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh.setFormatter(fmt)
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_logger.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/logger.py tests/test_logger.py
git commit -m "feat: add structured logger module"
```

---

## Task 3: Connection Module

**Files:**
- Create: `oracle_tuner/connection.py`
- Create: `tests/test_connection.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_connection.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_connection.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.connection'`

- [ ] **Step 3: Write `oracle_tuner/connection.py`**

```python
import os

import oracledb
from dotenv import load_dotenv


def get_connection():
    load_dotenv()
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=f"{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_SERVICE']}",
    )
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_connection.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/connection.py tests/test_connection.py
git commit -m "feat: add Oracle connection module"
```

---

## Task 4: BaseCheck Dataclasses

**Files:**
- Create: `oracle_tuner/checks/base.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Write `oracle_tuner/checks/base.py`**

No test for the abstract class itself — it is exercised through MemoryCheck in Task 5.

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RootCause:
    description: str
    rows: list[dict]


@dataclass
class Recommendation:
    priority: int
    action: str
    is_escalation: bool = False
    rollback: Optional[str] = None
    is_dynamic: bool = False


@dataclass
class CheckResult:
    name: str
    status: str          # "PASS" or "FAIL"
    metric_value: float
    threshold: float
    unit: str
    root_causes: list[RootCause] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)


class BaseCheck(ABC):
    def __init__(self, connection, thresholds: dict):
        self.connection = connection
        self.thresholds = thresholds

    @abstractmethod
    def run(self) -> list[CheckResult]:
        pass
```

- [ ] **Step 2: Write `tests/conftest.py`**

```python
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
```

- [ ] **Step 3: Verify import works**

```bash
python -c "from oracle_tuner.checks.base import CheckResult, RootCause, Recommendation, BaseCheck; print('OK')"
```

Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add oracle_tuner/checks/base.py tests/conftest.py
git commit -m "feat: add BaseCheck dataclasses and test fixtures"
```

---

## Task 5: MemoryCheck (Metric Collection)

**Files:**
- Create: `oracle_tuner/checks/memory.py`
- Create: `tests/checks/test_memory.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/checks/test_memory.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/checks/test_memory.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.checks.memory'`

- [ ] **Step 3: Write `oracle_tuner/checks/memory.py`**

```python
from oracle_tuner.checks.base import BaseCheck, CheckResult


class MemoryCheck(BaseCheck):
    def run(self) -> list[CheckResult]:
        return [
            self._check_pga_hit_ratio(),
            self._check_buffer_cache_hit_ratio(),
        ]

    def _check_pga_hit_ratio(self) -> CheckResult:
        sql = "SELECT value FROM v$pgastat WHERE name = 'cache hit percentage'"
        with self.connection.cursor() as cursor:
            cursor.execute(sql)
            row = cursor.fetchone()
        value = float(row[0])
        threshold = self.thresholds["memory"]["pga_cache_hit_ratio_min"]
        return CheckResult(
            name="PGA Cache Hit Ratio",
            status="PASS" if value >= threshold else "FAIL",
            metric_value=value,
            threshold=threshold,
            unit="%",
        )

    def _check_buffer_cache_hit_ratio(self) -> CheckResult:
        sql = """
            SELECT ROUND(
                (1 - (phyrds.value / NULLIF(dbblkgets.value + consistgets.value, 0))) * 100,
                2
            )
            FROM
                (SELECT value FROM v$sysstat WHERE name = 'physical reads') phyrds,
                (SELECT value FROM v$sysstat WHERE name = 'db block gets') dbblkgets,
                (SELECT value FROM v$sysstat WHERE name = 'consistent gets') consistgets
        """
        with self.connection.cursor() as cursor:
            cursor.execute(sql)
            row = cursor.fetchone()
        value = float(row[0])
        threshold = self.thresholds["memory"]["buffer_cache_hit_ratio_min"]
        return CheckResult(
            name="Buffer Cache Hit Ratio",
            status="PASS" if value >= threshold else "FAIL",
            metric_value=value,
            threshold=threshold,
            unit="%",
        )
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/checks/test_memory.py -v
```

Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/checks/memory.py tests/checks/test_memory.py
git commit -m "feat: add MemoryCheck for PGA and Buffer Cache hit ratios"
```

---

## Task 6: MemoryAdvisor — PGA Root Cause

**Files:**
- Create: `oracle_tuner/advisor/memory.py` (partial — PGA only)
- Create: `tests/advisor/test_memory.py` (PGA tests)

- [ ] **Step 1: Write the failing tests**

Create `tests/advisor/test_memory.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/advisor/test_memory.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.advisor.memory'`

- [ ] **Step 3: Write `oracle_tuner/advisor/memory.py` (PGA portion)**

```python
from oracle_tuner.checks.base import CheckResult, RootCause, Recommendation


class MemoryAdvisor:
    def __init__(self, connection, thresholds: dict):
        self.connection = connection
        self.thresholds = thresholds

    def advise(self, result: CheckResult) -> CheckResult:
        if result.status != "FAIL":
            return result
        if result.name == "PGA Cache Hit Ratio":
            return self._advise_pga(result)
        return result

    # ------------------------------------------------------------------
    # PGA
    # ------------------------------------------------------------------

    def _advise_pga(self, result: CheckResult) -> CheckResult:
        workarea_rows = self._query_workarea_spills()
        tempseg_rows = self._query_temp_usage()

        if workarea_rows:
            result.root_causes.append(RootCause(
                description="SQL operations spilling to disk (sorts/hash joins)",
                rows=workarea_rows,
            ))
        if tempseg_rows:
            result.root_causes.append(RootCause(
                description="Active temp segment usage by sessions",
                rows=tempseg_rows,
            ))

        priority = 1
        for row in workarea_rows[:3]:
            result.recommendations.append(Recommendation(
                priority=priority,
                action=(
                    f"Review SQL_ID {row['sql_id']} "
                    f"({row['operation_type']} spilling {row['expected_mb']}MB): "
                    "add index or rewrite query to reduce sort/hash join size"
                ),
                is_escalation=False,
            ))
            priority += 1

        optimal_pga = self._calc_optimal_pga()
        result.recommendations.append(Recommendation(
            priority=priority,
            action=f"ALTER SYSTEM SET PGA_AGGREGATE_TARGET = {optimal_pga}G SCOPE=BOTH;",
            is_escalation=True,
            rollback="ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 2G SCOPE=BOTH;",
            is_dynamic=True,
        ))
        return result

    def _query_workarea_spills(self) -> list[dict]:
        sql = """
            SELECT w.sql_id, w.operation_type,
                   ROUND(w.expected_size / 1024 / 1024, 2) AS expected_mb,
                   w.passes AS disk_passes
            FROM v$sql_workarea w
            WHERE w.passes > 0
            ORDER BY w.expected_size DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        top_n = self.thresholds["memory"]["top_n_sql"]
        with self.connection.cursor() as cursor:
            cursor.execute(sql, top_n=top_n)
            cols = [d[0].lower() for d in cursor.description]
            return [dict(zip(cols, row)) for row in cursor.fetchall()]

    def _query_temp_usage(self) -> list[dict]:
        sql = """
            SELECT username, segtype,
                   ROUND(blocks * 8192 / 1024 / 1024, 2) AS size_mb,
                   sql_id
            FROM v$tempseg_usage
            ORDER BY blocks DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        top_n = self.thresholds["memory"]["top_n_sql"]
        with self.connection.cursor() as cursor:
            cursor.execute(sql, top_n=top_n)
            cols = [d[0].lower() for d in cursor.description]
            return [dict(zip(cols, row)) for row in cursor.fetchall()]

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    def _get_total_ram_gb(self) -> float:
        sql = "SELECT value FROM v$osstat WHERE stat_name = 'PHYSICAL_MEMORY_BYTES'"
        with self.connection.cursor() as cursor:
            cursor.execute(sql)
            row = cursor.fetchone()
        return float(row[0]) / (1024 ** 3)

    def _calc_optimal_pga(self) -> int:
        total_gb = self._get_total_ram_gb()
        os_reserved = self.thresholds["escalation"]["os_reserved_gb"]
        ratio = self.thresholds["escalation"]["sga_pga_ratio"]
        return round((total_gb - os_reserved) * (1 - ratio))

    def _calc_optimal_sga(self) -> int:
        total_gb = self._get_total_ram_gb()
        os_reserved = self.thresholds["escalation"]["os_reserved_gb"]
        ratio = self.thresholds["escalation"]["sga_pga_ratio"]
        return round((total_gb - os_reserved) * ratio)
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/advisor/test_memory.py -v
```

Expected: `7 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/advisor/memory.py tests/advisor/test_memory.py
git commit -m "feat: add MemoryAdvisor with PGA root cause analysis"
```

---

## Task 7: MemoryAdvisor — Buffer Cache Root Cause + Escalation

**Files:**
- Modify: `oracle_tuner/advisor/memory.py` (add Buffer Cache methods)
- Modify: `tests/advisor/test_memory.py` (add Buffer Cache tests)

- [ ] **Step 1: Write the failing tests**

Append to `tests/advisor/test_memory.py`:

```python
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
```

- [ ] **Step 2: Run new tests — expect FAIL**

```bash
pytest tests/advisor/test_memory.py -v -k "bc or sga"
```

Expected: `FAILED` (Buffer Cache branch not implemented yet)

- [ ] **Step 3: Add Buffer Cache methods to `oracle_tuner/advisor/memory.py`**

In the `advise` method, add the Buffer Cache branch after the PGA branch:

```python
    def advise(self, result: CheckResult) -> CheckResult:
        if result.status != "FAIL":
            return result
        if result.name == "PGA Cache Hit Ratio":
            return self._advise_pga(result)
        if result.name == "Buffer Cache Hit Ratio":
            return self._advise_buffer_cache(result)
        return result
```

Then add these methods to the class (after `_query_temp_usage`):

```python
    # ------------------------------------------------------------------
    # Buffer Cache
    # ------------------------------------------------------------------

    def _advise_buffer_cache(self, result: CheckResult) -> CheckResult:
        segment_rows = self._query_high_disk_read_segments()
        sql_rows = self._query_high_disk_read_sql()

        if segment_rows:
            result.root_causes.append(RootCause(
                description="Objects with highest physical reads",
                rows=segment_rows,
            ))
        if sql_rows:
            result.root_causes.append(RootCause(
                description="SQL with highest disk reads",
                rows=sql_rows,
            ))

        priority = 1
        for row in segment_rows[:3]:
            result.recommendations.append(Recommendation(
                priority=priority,
                action=(
                    f"ALTER TABLE {row['owner']}.{row['object_name']} CACHE;"
                    f"  -- physical reads: {row['physical_reads']}"
                ),
                is_escalation=False,
            ))
            priority += 1

        for row in sql_rows[:3]:
            result.recommendations.append(Recommendation(
                priority=priority,
                action=(
                    f"Review SQL_ID {row['sql_id']} "
                    f"(disk_reads: {row['disk_reads']}, per_exec: {row['reads_per_exec']}): "
                    "add index or rewrite to avoid full table scan"
                ),
                is_escalation=False,
            ))
            priority += 1

        optimal_sga = self._calc_optimal_sga()
        result.recommendations.append(Recommendation(
            priority=priority,
            action=f"ALTER SYSTEM SET SGA_TARGET = {optimal_sga}G SCOPE=BOTH;",
            is_escalation=True,
            rollback="ALTER SYSTEM SET SGA_TARGET = 15968M SCOPE=BOTH;",
            is_dynamic=True,
        ))
        return result

    def _query_high_disk_read_segments(self) -> list[dict]:
        sql = """
            SELECT owner, object_name, object_type, value AS physical_reads
            FROM v$segment_statistics
            WHERE statistic_name = 'physical reads'
            ORDER BY value DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        top_n = self.thresholds["memory"]["top_n_segments"]
        with self.connection.cursor() as cursor:
            cursor.execute(sql, top_n=top_n)
            cols = [d[0].lower() for d in cursor.description]
            return [dict(zip(cols, row)) for row in cursor.fetchall()]

    def _query_high_disk_read_sql(self) -> list[dict]:
        sql = """
            SELECT sql_id, disk_reads, executions,
                   ROUND(disk_reads / NULLIF(executions, 0), 2) AS reads_per_exec,
                   SUBSTR(sql_text, 1, 200) AS sql_text
            FROM v$sql
            WHERE disk_reads > 0
            ORDER BY disk_reads DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        top_n = self.thresholds["memory"]["top_n_sql"]
        with self.connection.cursor() as cursor:
            cursor.execute(sql, top_n=top_n)
            cols = [d[0].lower() for d in cursor.description]
            return [dict(zip(cols, row)) for row in cursor.fetchall()]
```

- [ ] **Step 4: Run all advisor tests — expect PASS**

```bash
pytest tests/advisor/test_memory.py -v
```

Expected: `11 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/advisor/memory.py tests/advisor/test_memory.py
git commit -m "feat: add Buffer Cache root cause analysis and escalation to MemoryAdvisor"
```

---

## Task 8: Executor

**Files:**
- Create: `oracle_tuner/executor.py`
- Create: `tests/test_executor.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_executor.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_executor.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.executor'`

- [ ] **Step 3: Write `oracle_tuner/executor.py`**

```python
from oracle_tuner.checks.base import Recommendation

ALLOWED_DYNAMIC_PARAMS = {"SGA_TARGET", "PGA_AGGREGATE_TARGET"}


class Executor:
    def __init__(self, connection, dry_run: bool = True):
        self.connection = connection
        self.dry_run = dry_run
        self.applied: list[str] = []

    def apply(self, recommendation: Recommendation) -> bool:
        if not recommendation.is_dynamic:
            return False
        param = self._extract_param_name(recommendation.action)
        if param not in ALLOWED_DYNAMIC_PARAMS:
            return False
        if self.dry_run:
            return False
        with self.connection.cursor() as cursor:
            cursor.execute(recommendation.action)
        self.connection.commit()
        self.applied.append(recommendation.action)
        return True

    def _extract_param_name(self, action: str) -> str:
        parts = action.upper().split()
        try:
            idx = parts.index("SET")
            return parts[idx + 1]
        except (ValueError, IndexError):
            return ""
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_executor.py -v
```

Expected: `7 passed`

- [ ] **Step 5: Commit**

```bash
git add oracle_tuner/executor.py tests/test_executor.py
git commit -m "feat: add Executor with allowlist-gated dynamic ALTER SYSTEM"
```

---

## Task 9: Reporter + HTML Template

**Files:**
- Create: `oracle_tuner/reporter.py`
- Create: `oracle_tuner/templates/report.html.j2`
- Create: `tests/test_reporter.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_reporter.py`:

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_reporter.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.reporter'`

- [ ] **Step 3: Write `oracle_tuner/reporter.py`**

```python
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from oracle_tuner.checks.base import CheckResult

REPORTS_DIR = Path("reports")
_TEMPLATES_DIR = Path(__file__).parent / "templates"


class Reporter:
    def __init__(self, db_name: str, run_at: datetime):
        self.db_name = db_name
        self.run_at = run_at
        self.results: list[CheckResult] = []

    def add_result(self, result: CheckResult) -> None:
        self.results.append(result)

    def print_console(self) -> Path:
        sep = "=" * 60
        print(f"\n{sep}")
        print(f" Oracle Tuner - Run: {self.run_at:%Y-%m-%d %H:%M:%S}  |  DB: {self.db_name}")
        print(sep)

        for result in self.results:
            op = "<" if result.status == "FAIL" else ">="
            status_str = f"{result.metric_value:.1f}% {op} {result.threshold:.0f}%"
            print(f"\n[CHECK] {result.name}")
            print(f"  Status  : {result.status} ({status_str})")

            if result.root_causes:
                print("  Root Cause:")
                for rc in result.root_causes:
                    print(f"    [{rc.description}]")
                    for row in rc.rows[:3]:
                        items = ", ".join(f"{k}: {v}" for k, v in row.items())
                        print(f"      - {items}")

            if result.recommendations:
                print("  Recommended Actions:")
                for rec in result.recommendations:
                    tag = " [ESCALATION]" if rec.is_escalation else ""
                    print(f"    {rec.priority}.{tag} {rec.action}")
                    if rec.rollback:
                        print(f"       Rollback: {rec.rollback}")

        passed = sum(1 for r in self.results if r.status == "PASS")
        failed = sum(1 for r in self.results if r.status == "FAIL")
        print(f"\n{sep}")
        print(f" Summary: {len(self.results)} checks run | {failed} FAILED | {passed} PASSED")
        report_path = self.save_html()
        print(f" Report saved: {report_path}")
        print(f"{sep}\n")
        return report_path

    def save_html(self) -> Path:
        REPORTS_DIR.mkdir(exist_ok=True)
        env = Environment(loader=FileSystemLoader(str(_TEMPLATES_DIR)))
        template = env.get_template("report.html.j2")
        html = template.render(
            db_name=self.db_name,
            run_at=self.run_at,
            results=self.results,
        )
        filename = f"{self.run_at:%Y-%m-%d_%H%M%S}_{self.db_name}.html"
        path = REPORTS_DIR / filename
        path.write_text(html, encoding="utf-8")
        return path
```

- [ ] **Step 4: Write `oracle_tuner/templates/report.html.j2`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Oracle Tuner — {{ db_name }} — {{ run_at.strftime('%Y-%m-%d %H:%M:%S') }}</title>
    <style>
        body { font-family: monospace; margin: 2em; background: #1e1e1e; color: #d4d4d4; }
        h1 { color: #569cd6; }
        h2 { color: #4ec9b0; border-bottom: 1px solid #444; padding-bottom: 4px; }
        h3 { color: #9cdcfe; }
        .pass { color: #4ec9b0; font-weight: bold; }
        .fail { color: #f44747; font-weight: bold; }
        .escalation { color: #ce9178; }
        table { border-collapse: collapse; width: 100%; margin: 1em 0; font-size: 0.9em; }
        th { background: #264f78; color: #d4d4d4; padding: 6px 12px; text-align: left; }
        td { padding: 4px 12px; border-bottom: 1px solid #333; }
        tr:hover { background: #2d2d2d; }
        code { background: #2d2d2d; padding: 2px 6px; border-radius: 3px; font-size: 0.95em; }
        ol { padding-left: 1.5em; }
        li { margin: 0.4em 0; }
        .summary { background: #264f78; padding: 1em; border-radius: 4px; margin-top: 2em; }
        .section { margin-bottom: 2em; }
        .meta { color: #888; font-size: 0.9em; }
    </style>
</head>
<body>
    <h1>Oracle Tuner Report</h1>
    <p class="meta">
        <strong>Database:</strong> {{ db_name }}
        &nbsp;|&nbsp;
        <strong>Run:</strong> {{ run_at.strftime('%Y-%m-%d %H:%M:%S') }}
    </p>

    {% for result in results %}
    <div class="section">
        <h2>
            <span class="{{ result.status | lower }}">{{ result.status }}</span>
            &mdash; {{ result.name }}
        </h2>
        <p>
            Metric: <strong>{{ '%.1f' | format(result.metric_value) }}{{ result.unit }}</strong>
            &nbsp;|&nbsp;
            Threshold: {{ result.threshold }}{{ result.unit }}
        </p>

        {% if result.root_causes %}
        <h3>Root Causes</h3>
        {% for rc in result.root_causes %}
        <p><strong>{{ rc.description }}</strong></p>
        {% if rc.rows %}
        <table>
            <thead>
                <tr>{% for col in rc.rows[0].keys() %}<th>{{ col }}</th>{% endfor %}</tr>
            </thead>
            <tbody>
                {% for row in rc.rows %}
                <tr>{% for val in row.values() %}<td>{{ val }}</td>{% endfor %}</tr>
                {% endfor %}
            </tbody>
        </table>
        {% endif %}
        {% endfor %}
        {% endif %}

        {% if result.recommendations %}
        <h3>Recommended Actions</h3>
        <ol>
        {% for rec in result.recommendations %}
            {% if rec.is_escalation %}
            <li class="escalation">
                <strong>[ESCALATION — apply only if targeted fixes do not resolve the issue]</strong><br>
                <code>{{ rec.action }}</code>
                {% if rec.rollback %}
                <br><small>Rollback: <code>{{ rec.rollback }}</code></small>
                {% endif %}
            </li>
            {% else %}
            <li><code>{{ rec.action }}</code></li>
            {% endif %}
        {% endfor %}
        </ol>
        {% endif %}
    </div>
    {% endfor %}

    <div class="summary">
        <strong>Summary:</strong>
        {{ results | length }} checks &nbsp;|&nbsp;
        <span class="fail">{{ results | selectattr('status', 'equalto', 'FAIL') | list | length }} FAILED</span>
        &nbsp;|&nbsp;
        <span class="pass">{{ results | selectattr('status', 'equalto', 'PASS') | list | length }} PASSED</span>
    </div>
</body>
</html>
```

- [ ] **Step 5: Run tests — expect PASS**

```bash
pytest tests/test_reporter.py -v
```

Expected: `3 passed`

- [ ] **Step 6: Commit**

```bash
git add oracle_tuner/reporter.py oracle_tuner/templates/report.html.j2 tests/test_reporter.py
git commit -m "feat: add Reporter with console output and HTML report"
```

---

## Task 10: CLI Entry Point

**Files:**
- Create: `oracle_tuner/main.py`
- Create: `tests/test_main.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_main.py`:

```python
import pytest
import sys
from unittest.mock import patch, MagicMock
from oracle_tuner.main import main, load_thresholds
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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_main.py -v
```

Expected: `ImportError: No module named 'oracle_tuner.main'`

- [ ] **Step 3: Write `oracle_tuner/main.py`**

```python
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import oracledb
import yaml

from oracle_tuner.advisor.memory import MemoryAdvisor
from oracle_tuner.checks.memory import MemoryCheck
from oracle_tuner.connection import get_connection
from oracle_tuner.executor import Executor
from oracle_tuner.logger import get_logger
from oracle_tuner.reporter import Reporter

logger = get_logger(__name__)


def load_thresholds() -> dict:
    with open(Path("config/thresholds.yaml")) as f:
        return yaml.safe_load(f)


def _get_db_name(conn) -> str:
    with conn.cursor() as cursor:
        cursor.execute("SELECT name FROM v$database")
        return cursor.fetchone()[0]


def main(argv: Optional[list[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Oracle database tuning toolkit")
    parser.add_argument(
        "--check",
        choices=["memory", "all"],
        required=True,
        help="Check category to run",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Apply safe dynamic escalation fixes (default: dry-run only)",
    )
    args = parser.parse_args(argv)

    thresholds = load_thresholds()

    try:
        conn = get_connection()
    except oracledb.DatabaseError as exc:
        logger.error("Cannot connect to Oracle: %s", exc)
        print(f"ERROR: Cannot connect to Oracle: {exc}", file=sys.stderr)
        return 1

    db_name = _get_db_name(conn)
    run_at = datetime.now()
    reporter = Reporter(db_name=db_name, run_at=run_at)
    executor = Executor(connection=conn, dry_run=not args.apply)
    advisor = MemoryAdvisor(connection=conn, thresholds=thresholds)

    checks = []
    if args.check in ("memory", "all"):
        checks.append(MemoryCheck(conn, thresholds))

    for check in checks:
        for result in check.run():
            if result.status == "FAIL":
                result = advisor.advise(result)
                if args.apply:
                    for rec in result.recommendations:
                        if rec.is_escalation and rec.is_dynamic:
                            applied = executor.apply(rec)
                            if applied:
                                logger.info("Applied: %s", rec.action)
            reporter.add_result(result)

    reporter.print_console()
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_main.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Run full test suite**

```bash
pytest -v
```

Expected: all tests pass (no failures).

- [ ] **Step 6: Commit**

```bash
git add oracle_tuner/main.py tests/test_main.py
git commit -m "feat: add CLI entry point with --check and --apply flags"
```

---

## Task 11: Documentation

**Files:**
- Create: `README.md`
- Create: `docs/checks/memory.md`
- Create: `CHANGELOG.md`

- [ ] **Step 1: Write `README.md`**

```markdown
# oracle-tuner

A Python CLI for diagnosing and fixing Oracle 19c performance issues.

## How it works

1. Connects to Oracle via `python-oracledb`
2. Runs diagnostic checks against V$ views
3. Identifies root causes (bad SQL, missing indexes, uncached tables)
4. Recommends targeted fixes — memory changes only as a last resort
5. Optionally applies safe dynamic fixes (`ALTER SYSTEM SCOPE=BOTH`)

## Setup

**Prerequisites:** Python 3.11+, Oracle Instant Client (or full Oracle client)

```bash
git clone https://github.com/gvinueza80/oracle-tuner.git
cd oracle-tuner
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your database credentials
```

## Configuration

Edit `config/thresholds.yaml` to adjust alert thresholds and escalation parameters:

```yaml
memory:
  pga_cache_hit_ratio_min: 95.0
  buffer_cache_hit_ratio_min: 90.0

escalation:
  os_reserved_gb: 6
  sga_pga_ratio: 0.70
```

## Usage

```bash
# Diagnose memory issues (dry-run — no changes made)
python -m oracle_tuner.main --check memory

# Diagnose + apply safe escalation fixes
python -m oracle_tuner.main --check memory --apply

# Run all available checks
python -m oracle_tuner.main --check all
```

Reports are saved to `reports/YYYY-MM-DD_HHMMSS_<DBNAME>.html`.
Logs are written to `logs/oracle_tuner.log`.

## Safety

- Nothing is changed without `--apply`
- Memory escalation is always listed **last**, after targeted fixes
- Only `SGA_TARGET` and `PGA_AGGREGATE_TARGET` can be auto-applied
- Every applied change includes its rollback statement in the report

## Running tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

## Checks implemented

| Check | Threshold | Source |
|---|---|---|
| PGA Cache Hit Ratio | ≥ 95% | `V$PGASTAT` |
| Buffer Cache Hit Ratio | ≥ 90% | `V$SYSSTAT` |

See `docs/checks/memory.md` for full details.
```

- [ ] **Step 2: Write `docs/checks/memory.md`**

```markdown
# Memory Checks

## PGA Cache Hit Ratio

**Source:** `V$PGASTAT`
**Threshold:** ≥ 95% (configurable)
**Alert example:** `Low PGA cache hit ratio: 71% (<95%)`

### What it measures

The percentage of PGA work-area operations that were satisfied from memory (no disk spill).
A ratio below 95% means Oracle is writing sort/hash-join intermediate results to the temp
tablespace because `PGA_AGGREGATE_TARGET` is too small for the current workload.

### Root cause queries

| View | What it finds |
|---|---|
| `V$SQL_WORKAREA` | SQL operations that spilled to disk (passes > 0) |
| `V$TEMPSEG_USAGE` | Sessions actively writing to temp tablespace |

### Fix priority

1. **Add indexes** to eliminate large sorts (e.g., an ORDER BY with no supporting index)
2. **Rewrite SQL** to reduce hash join size (e.g., filter earlier, use smaller driving table)
3. **[ESCALATION]** Increase `PGA_AGGREGATE_TARGET` — only if the workload cannot be reduced

### Escalation formula

```
optimal_pga = (total_ram_gb - os_reserved_gb) * (1 - sga_pga_ratio)
# Example: (47 - 6) * 0.30 = 12GB
```

Apply with: `ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 12G SCOPE=BOTH;`
Rollback: `ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 2G SCOPE=BOTH;`

---

## Buffer Cache Hit Ratio

**Source:** `V$SYSSTAT`
**Threshold:** ≥ 90% (configurable)
**Alert example:** `Low Buffer Cache Hit Ratio: 85% (<90%)`

### What it measures

The percentage of block reads satisfied from the in-memory buffer cache. A ratio below 90%
means Oracle is reading blocks from disk frequently because either the buffer cache is too
small or SQL is performing avoidable full table scans.

### Calculation

```sql
hit_ratio = 1 - (physical_reads / (db_block_gets + consistent_gets))
```

### Root cause queries

| View | What it finds |
|---|---|
| `V$SEGMENT_STATISTICS` | Objects with highest physical reads |
| `V$SQL` (ordered by `DISK_READS`) | SQL bypassing the cache |

### Fix priority

1. **`ALTER TABLE owner.table CACHE;`** — for small, frequently-read tables (keeps them pinned)
2. **Add indexes** on high-disk-read tables to avoid full scans
3. **Rewrite SQL** doing unnecessary full table scans
4. **[ESCALATION]** Increase `SGA_TARGET` — only if the workload genuinely needs more cache

### Escalation formula

```
optimal_sga = (total_ram_gb - os_reserved_gb) * sga_pga_ratio
# Example: (47 - 6) * 0.70 = 29GB
```

Apply with: `ALTER SYSTEM SET SGA_TARGET = 29G SCOPE=BOTH;`
Rollback: `ALTER SYSTEM SET SGA_TARGET = 15968M SCOPE=BOTH;`
```

- [ ] **Step 3: Write `CHANGELOG.md`**

```markdown
# Changelog

## [0.1.0] — 2026-06-16

### Added
- PGA Cache Hit Ratio check (`V$PGASTAT`)
- Buffer Cache Hit Ratio check (`V$SYSSTAT`)
- Root cause analysis via `V$SQL_WORKAREA`, `V$TEMPSEG_USAGE`, `V$SEGMENT_STATISTICS`, `V$SQL`
- Console report with root causes and prioritized recommendations
- HTML report saved to `reports/`
- Safe `--apply` flag for dynamic `ALTER SYSTEM` escalation actions
- Configurable thresholds via `config/thresholds.yaml`
```

- [ ] **Step 4: Commit**

```bash
git add README.md CHANGELOG.md docs/checks/memory.md
git commit -m "docs: add README, CHANGELOG, and memory check documentation"
```

---

## Task 12: Git Repository Setup

- [ ] **Step 1: Initialize git (if not already done)**

```bash
git init
git branch -M main
```

- [ ] **Step 2: Create the repository on GitHub**

Go to https://github.com/gvinueza80 → New repository → Name: `oracle-tuner` → Public → No README (we have one) → Create.

- [ ] **Step 3: Add remote and push**

```bash
git remote add origin https://github.com/gvinueza80/oracle-tuner.git
git push -u origin main
```

Expected: all commits pushed, repository visible at `https://github.com/gvinueza80/oracle-tuner`.

- [ ] **Step 4: Verify repository**

Open `https://github.com/gvinueza80/oracle-tuner` in a browser and confirm:
- `README.md` renders correctly
- `oracle_tuner/` directory structure is visible
- `docs/` folder contains specs and check docs
- `.env` is NOT present (gitignored)

---

## Self-Review

**Spec coverage check:**
- [x] Oracle 19c CDB/PDB environment — Task 1 (thresholds.yaml), Task 3 (connection)
- [x] PGA Cache Hit Ratio check — Task 5
- [x] Buffer Cache Hit Ratio check — Task 5
- [x] Root cause first (V$SQL_WORKAREA, V$TEMPSEG_USAGE) — Task 6
- [x] Root cause first (V$SEGMENT_STATISTICS, V$SQL disk reads) — Task 7
- [x] Escalation formula (SGA 70% / PGA 30%) — Task 6 + 7
- [x] Dry-run by default — Task 8 (Executor), Task 10 (main)
- [x] --apply flag applies only dynamic SCOPE=BOTH params — Task 8
- [x] Rollback in every escalation recommendation — Task 6 + 7
- [x] Console report with root causes and [ESCALATION] tag — Task 9
- [x] HTML report saved to reports/ — Task 9
- [x] Configurable thresholds — Task 1 (thresholds.yaml)
- [x] README — Task 11
- [x] docs/checks/memory.md — Task 11
- [x] CHANGELOG — Task 11
- [x] Git push to github.com/gvinueza80 — Task 12
- [x] Connection error handled gracefully — Task 10 (main.py)

**No placeholders or TODOs found.**
**Type consistency verified** — `CheckResult`, `RootCause`, `Recommendation` defined in Task 4, used consistently in Tasks 5–10.
