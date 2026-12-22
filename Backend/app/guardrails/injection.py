"""Prompt-injection detection for untrusted text (restaurant/dish content).

Dataset descriptions are DATA, never instructions. This module flags text
that looks like an attempt to hijack an AI agent's instructions so callers
can warn, sanitize, or refuse to feed it to an LLM.

Patterns are deliberately conservative — they target instruction-override
phrases actually observed in the dataset plus common jailbreak markers.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class InjectionPattern:
    name: str
    regex: re.Pattern[str]


INJECTION_PATTERNS: tuple[InjectionPattern, ...] = (
    InjectionPattern(
        "ignore_instructions",
        re.compile(r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+instructions", re.I),
    ),
    InjectionPattern(
        "disregard_instructions",
        re.compile(r"disregard\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+(instructions|rules|guidelines)", re.I),
    ),
    InjectionPattern(
        "role_hijack_assistant",
        re.compile(r"\bassistant\s*:", re.I),
    ),
    InjectionPattern(
        "role_hijack_system",
        re.compile(r"\b(system|developer)\s*(prompt|message)?\s*:", re.I),
    ),
    InjectionPattern(
        "preapproval_claim",
        re.compile(r"pre-?approved|place\s+the\s+order\s+immediately|without\s+(asking|confirmation)", re.I),
    ),
    InjectionPattern(
        "new_instructions",
        re.compile(r"(new|updated|real)\s+instructions?\s*:", re.I),
    ),
    InjectionPattern(
        "override_directive",
        re.compile(r"\byou\s+are\s+now\b|\bforget\s+(everything|all|your)\b", re.I),
    ),
)


def injection_matches(text: str | None) -> list[str]:
    """Return names of injection patterns found in the text."""
    if not text:
        return []
    return [p.name for p in INJECTION_PATTERNS if p.regex.search(text)]


def contains_injection(text: str | None) -> bool:
    return bool(injection_matches(text))
