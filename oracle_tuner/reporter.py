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
