"""Evals test fixtures: repo root on sys.path; eval-user cleanup."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Evals.config import INTENTS_PATH  # noqa: E402
from Evals.datasets.loader import load_intents  # noqa: E402


@pytest.fixture(scope="session")
def intents_dataset():
    return load_intents(INTENTS_PATH)


@pytest.fixture(autouse=True)
def _cleanup_eval_users():
    yield
    from Evals.runners.harness import cleanup_eval_users
    cleanup_eval_users()
