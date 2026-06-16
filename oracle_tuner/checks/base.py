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
