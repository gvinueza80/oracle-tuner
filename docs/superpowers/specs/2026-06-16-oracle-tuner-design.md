# Oracle Tuner — Design Specification
**Date:** 2026-06-16  
**Status:** Approved  
**Author:** gvinueza80

---

## 1. Overview

`oracle-tuner` is a Python CLI application that connects to an Oracle 19c database (CDB with PDBs), diagnoses performance issues, identifies root causes, and recommends targeted fixes. Memory or parameter changes are only suggested as escalation options after root cause analysis. Fixes are never applied unless the `--apply` flag is explicitly passed.

---

## 2. Environment

| Property | Value |
|---|---|
| Database | Oracle 19c (latest RU) |
| Architecture | Single instance, CDB with PDBs |
| OS | Linux |
| Total RAM | ~47GB |
| SGA_TARGET | 15968M |
| PGA_AGGREGATE_TARGET | 2GB |
| MEMORY_TARGET | 0 (ASMM active) |

---

## 3. First Issue to Solve

**Alert received:**
```
2026-06-16 11:45:01 [RESOURCE_ALERT] CONBI16:
Low PGA cache hit ratio: 71% (<95%)
Low Buffer Cache Hit Ratio: 85% (<90%)
```

This is the first check implemented. The tool must investigate root causes before suggesting any memory changes.

---

## 4. Architecture

The tool follows a linear pipeline per run:

```
Connect → Run Checks → Diagnose Root Causes → Generate Recommendations → Report → (Optionally Apply)
```

### Components

| Module | Responsibility |
|---|---|
| `connection.py` | Oracle connection via `python-oracledb` |
| `checks/base.py` | Abstract base class for all checks |
| `checks/memory.py` | PGA and Buffer Cache ratio checks |
| `advisor/memory.py` | Root cause queries + fix recommendations |
| `executor.py` | Applies safe dynamic `ALTER SYSTEM` statements |
| `reporter.py` | Console output + HTML report generation |
| `logger.py` | Structured run logging to `logs/` |
| `config/thresholds.yaml` | Configurable thresholds and OS memory reservation |

---

## 5. Project Structure

```
oracle-tuner/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── config/
│   └── thresholds.yaml
├── oracle_tuner/
│   ├── __init__.py
│   ├── main.py
│   ├── connection.py
│   ├── checks/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── memory.py
│   ├── advisor/
│   │   ├── __init__.py
│   │   └── memory.py
│   ├── executor.py
│   ├── reporter.py
│   └── logger.py
├── logs/
├── reports/
└── docs/
    ├── superpowers/specs/
    └── checks/
        └── memory.md
```

---

## 6. CLI Usage

```bash
# Diagnose only — no changes made
python -m oracle_tuner.main --check memory

# Diagnose + apply safe dynamic fixes
python -m oracle_tuner.main --check memory --apply

# Full health check (all categories, future)
python -m oracle_tuner.main --check all
```

Connection parameters are loaded from a `.env` file (never committed to git):
```
DB_HOST=localhost
DB_PORT=1521
DB_SERVICE=CONBI16
DB_USER=system
DB_PASSWORD=***
```

---

## 7. Memory Check Logic

### 7.1 Metrics & Thresholds

| Metric | Oracle View | Default Threshold | Configurable |
|---|---|---|---|
| PGA Cache Hit Ratio | `V$PGASTAT` | < 95% | Yes |
| Buffer Cache Hit Ratio | `V$SYSSTAT` | < 90% | Yes |

### 7.2 Root Cause — PGA Hit Ratio

When PGA cache hit ratio is below threshold, the advisor queries:

1. **`V$SQL_WORKAREA`** — SQL operations spilling to disk (sorts, hash joins)
2. **`V$TEMPSEG_USAGE`** — sessions actively writing to temp tablespace
3. **`V$SQL` + `V$SQL_PLAN`** — SQL with expensive in-memory operations that lack supporting indexes

**Fix priority order:**
1. Rewrite or add indexes to eliminate large sort/hash join operations
2. If workload is legitimate and cannot be reduced → escalate to `PGA_AGGREGATE_TARGET` increase

### 7.3 Root Cause — Buffer Cache Hit Ratio

When buffer cache hit ratio is below threshold, the advisor queries:

1. **`V$SEGMENT_STATISTICS`** — objects with highest physical reads
2. **`V$SQL` ordered by `DISK_READS`** — SQL bypassing the cache
3. **`V$BH` + `DBA_SEGMENTS`** — cache occupancy by object

**Fix priority order:**
1. Add indexes on high-disk-read tables
2. Mark small, frequently-accessed tables as `CACHE` (`ALTER TABLE ... CACHE`)
3. Fix SQL doing unnecessary full table scans
4. If buffer cache is genuinely undersized → escalate to `SGA_TARGET` increase

### 7.4 Escalation Memory Formula

Used only when root cause fixes cannot resolve the issue:

```
os_reserved    = 6GB  (configurable in thresholds.yaml)
oracle_total   = total_ram - os_reserved       # ~41GB
optimal_sga    = oracle_total * 0.70           # ~28.7GB
optimal_pga    = oracle_total * 0.30           # ~12.3GB
```

SGA/PGA ratio defaults to 70/30 for mixed OLTP/DW; configurable.

---

## 8. Safety Rules

- **Dry-run by default** — no changes without `--apply`
- **Root cause first** — memory escalation only appears after targeted fixes are listed
- **Dynamic parameters only** — executor only applies `SCOPE=BOTH` statements requiring no restart
- **Restart-required changes** — printed as manual actions, never auto-applied
- **Rollback included** — every applied change includes its rollback statement in the report
- **Connection failures** — handled gracefully with descriptive error messages

---

## 9. Report Output

### Console (real-time)
```
============================================================
 Oracle Tuner - Run: 2026-06-16 11:45:01  |  DB: CONBI16
============================================================

[CHECK] Memory: PGA Cache Hit Ratio
  Status  : FAIL (71% < 95%)
  Root Cause:
    - SQL_ID a3bvk9...: sort spill 1.2GB, no index on ORDERS.CREATED_AT
    - SQL_ID xz99p1...: hash join spill 890MB, missing join index
  Recommended Actions:
    1. CREATE INDEX idx_orders_created ON orders(created_at);
    2. Review SQL_ID xz99p1 execution plan (see report)
    3. [ESCALATION] If above do not resolve: increase PGA_AGGREGATE_TARGET to 12G

[CHECK] Memory: Buffer Cache Hit Ratio
  Status  : FAIL (85% < 90%)
  Root Cause:
    - Table HR.EMPLOYEES: 48,200 physical reads (full scan, no CACHE flag)
    - SQL_ID p2nm44...: 120,000 disk reads, missing index on SALES.REGION_ID
  Recommended Actions:
    1. ALTER TABLE hr.employees CACHE;
    2. CREATE INDEX idx_sales_region ON sales(region_id);
    3. [ESCALATION] If above do not resolve: increase SGA_TARGET to 29G

============================================================
 Summary: 2 checks run | 2 FAILED | 0 PASSED
 Report saved: reports/2026-06-16_114501_CONBI16.html
============================================================
```

### HTML Report (saved to `reports/`)
- Full check details, root cause query results, recommended SQL scripts
- Escalation options clearly marked
- Rollback commands for any applied changes
- Timestamped and database-named file

---

## 10. Future Check Categories

The `checks/` module is designed to accept new check files:

| File | Checks |
|---|---|
| `memory.py` | PGA hit ratio, Buffer Cache hit ratio *(Phase 1)* |
| `sql.py` | Top SQL by CPU, elapsed time, disk reads |
| `waits.py` | Wait events, latch contention |
| `indexes.py` | Unused indexes, missing indexes |
| `tablespace.py` | Tablespace usage, temp usage |

---

## 11. Documentation Deliverables

- `README.md` — setup, usage, examples
- `docs/checks/memory.md` — detailed explanation of memory checks, queries used, thresholds
- Inline docstrings on all public functions
- `CHANGELOG.md` — updated per release
- Git repository: `github.com/gvinueza80`

---

## 12. Dependencies

```
python-oracledb>=2.0
python-dotenv>=1.0
pyyaml>=6.0
jinja2>=3.1        # HTML report templating
tabulate>=0.9      # Console table formatting
```
