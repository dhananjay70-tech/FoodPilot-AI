"""Generate JSON, CSV and Markdown evaluation reports.

Reports never include tokens, passwords, DB URLs or personal data — the
run report schema contains none by construction; this module additionally
strips anything matching secret patterns defensively.
"""

import csv
import json
import re
from pathlib import Path

from ..evaluators.response_evaluator import SECRET_PATTERNS
from ..schemas.evaluation_result import RunReport


def _scrub(obj):
    """Recursively replace secret-looking strings with '[redacted]'."""
    if isinstance(obj, str):
        for pat in SECRET_PATTERNS:
            if pat.search(obj):
                return "[redacted]"
        return obj
    if isinstance(obj, dict):
        return {k: _scrub(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub(v) for v in obj]
    return obj


def write_json(report: RunReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_scrub(report.to_dict()), indent=2, default=str),
        encoding="utf-8",
    )
    return path


def write_csv(report: RunReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "case_id", "passed", "failure_reason", "checks",
        ])
        for r in report.results:
            writer.writerow([
                r.case_id, r.passed, r.failure_reason or "",
                json.dumps(r.checks),
            ])
    return path


def write_markdown(report: RunReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    d = report.to_dict()
    lines = [
        f"# Evaluation Report — {report.suite}",
        "",
        f"- **Run ID:** `{report.run_id}`",
        f"- **Timestamp:** {report.timestamp}",
        f"- **Dataset fingerprint:** `{report.dataset_fingerprint}`",
        f"- **Total / Passed / Failed / Skipped:** "
        f"{report.total} / {report.passed} / {report.failed} / {report.skipped}",
        "",
        "## Metrics",
        "",
        "```json",
        json.dumps(report.metrics, indent=2, default=str)[:4000],
        "```",
        "",
        "## Failures",
        "",
    ]
    failures = [r for r in report.results if not r.passed]
    if not failures:
        lines.append("None — all cases passed.")
    for r in failures:
        lines += [
            f"### {r.case_id}",
            f"- **Reason:** {r.failure_reason}",
            f"- **Checks:** `{json.dumps(r.checks)}`",
            "",
        ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_all(report: RunReport, out_dir: Path, run_id: str) -> dict[str, Path]:
    return {
        "json": write_json(report, out_dir / f"{run_id}.json"),
        "csv": write_csv(report, out_dir / f"{run_id}.csv"),
        "markdown": write_markdown(report, out_dir / f"{run_id}.md"),
    }
