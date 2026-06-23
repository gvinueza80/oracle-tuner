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
