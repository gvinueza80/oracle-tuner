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
