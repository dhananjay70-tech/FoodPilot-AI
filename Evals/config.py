"""Evaluation framework configuration."""

import os
import sys
from pathlib import Path

EVALS_ROOT = Path(__file__).resolve().parent          # Evals/
PROJECT_ROOT = EVALS_ROOT.parent                       # repo root
DATASET_DIR = PROJECT_ROOT / "dataset"
INTENTS_PATH = DATASET_DIR / "intents.json"
SCENARIOS_DIR = EVALS_ROOT / "scenarios"
REPORTS_DIR = EVALS_ROOT / "reports"
MANIFEST_PATH = EVALS_ROOT / "datasets" / "integrity_manifest.json"

# Put Backend and MCP_Server on sys.path so evals reuse the real services
# and MCP tool functions — never duplicated logic.
for _p in (PROJECT_ROOT / "Backend", PROJECT_ROOT / "MCP_Server"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# Deterministic partition seed (configurable via env).
PARTITION_SEED = int(os.environ.get("EVAL_PARTITION_SEED", "42"))

# dataset/README.md requires at least 25 intents run end-to-end.
MIN_INTENT_CASES = 25
