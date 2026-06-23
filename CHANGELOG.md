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
