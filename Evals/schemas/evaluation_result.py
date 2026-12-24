"""Schemas for evaluation cases and results."""

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class StepResult:
    """One tool call executed during an evaluation run."""

    tool: str
    arguments: dict
    success: bool
    data: dict | None = None
    error_code: str | None = None
    latency_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "tool": self.tool,
            "arguments": self.arguments,
            "success": self.success,
            "error_code": self.error_code,
            "latency_ms": round(self.latency_ms, 2),
        }


@dataclass
class EvaluationResult:
    """Outcome of evaluating one case."""

    case_id: str
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    details: dict = field(default_factory=dict)
    failure_reason: str | None = None
    steps: list[StepResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "passed": self.passed,
            "checks": self.checks,
            "details": self.details,
            "failure_reason": self.failure_reason,
            "steps": [s.to_dict() for s in self.steps],
        }


@dataclass
class RunReport:
    """Aggregate result of an evaluation run."""

    run_id: str
    timestamp: str
    suite: str
    dataset_fingerprint: str | None
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    results: list[EvaluationResult] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    load_reports: list[dict] = field(default_factory=list)
    config: dict = field(default_factory=dict)

    @staticmethod
    def new_run_id(suite: str) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        import uuid
        return f"{suite}-{ts}-{uuid.uuid4().hex[:8]}"

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "timestamp": self.timestamp,
            "suite": self.suite,
            "dataset_fingerprint": self.dataset_fingerprint,
            "config": self.config,
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "metrics": self.metrics,
            "load_reports": self.load_reports,
            "results": [r.to_dict() for r in self.results],
        }
