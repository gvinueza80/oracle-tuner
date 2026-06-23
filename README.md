# oracle-tuner

A Python CLI for diagnosing and fixing Oracle 19c performance issues.

## How it works

1. Connects to Oracle via `python-oracledb`
2. Runs diagnostic checks against V$ views
3. Identifies root causes (bad SQL, missing indexes, uncached tables)
4. Recommends targeted fixes — memory changes only as a last resort
5. Optionally applies safe dynamic fixes (`ALTER SYSTEM SCOPE=BOTH`)

## Setup

**Prerequisites:** Python 3.11–3.13, Oracle Instant Client (or full Oracle client)

```bash
git clone https://github.com/gvinueza80/oracle-tuner.git
cd oracle-tuner
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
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
