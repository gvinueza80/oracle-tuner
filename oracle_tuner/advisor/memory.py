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
