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
