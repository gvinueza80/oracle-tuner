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
