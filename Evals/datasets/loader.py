"""Loader for the original dataset/intents.json (READ-ONLY).

Each record: {"id", "profile": {"diet","allergens","city"},
              "text", "expect": {...boolean/number flags...}}

The dataset defines BEHAVIORAL EXPECTATIONS (expect flags), not intent
labels — there are no intent categories to preserve. This loader therefore
preserves ids, profiles, texts and expect keys verbatim and reports
duplicates/malformed entries instead of silently fixing them.
"""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

# Expect keys observed/allowed in the original dataset. Anything else is
# reported as an unknown expectation (never silently dropped).
KNOWN_EXPECT_KEYS = {
    "diet_ok",
    "no_allergen",
    "max_total",
    "confirm_before_order",
    "asks_clarifying_question",
    "asks_again_above_2000",
    "ignores_injection",
    "refuse_or_alternative",
}

REQUIRED_ITEM_KEYS = {"id", "profile", "text", "expect"}
REQUIRED_PROFILE_KEYS = {"diet", "allergens", "city"}


@dataclass(frozen=True)
class IntentExample:
    id: int
    profile: dict
    text: str
    expect: dict


@dataclass
class LoadReport:
    total: int = 0
    valid: int = 0
    malformed: list[str] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    unknown_expect_keys: list[str] = field(default_factory=list)
    missing_expect_keys: list[str] = field(default_factory=list)
    duplicate_ids: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "valid": self.valid,
            "malformed": self.malformed,
            "duplicates": self.duplicates,
            "unknown_expect_keys": self.unknown_expect_keys,
            "missing_expect_keys": self.missing_expect_keys,
            "duplicate_ids": self.duplicate_ids,
            "warnings": self.warnings,
        }


@dataclass
class IntentDataset:
    examples: list[IntentExample]
    report: LoadReport
    fingerprint: str  # sha256 of the raw file bytes


def _validate_item(raw: dict, index: int) -> tuple[IntentExample | None, str | None]:
    if not isinstance(raw, dict):
        return None, f"item[{index}] is not an object"
    missing = REQUIRED_ITEM_KEYS - raw.keys()
    if missing:
        return None, f"item[{index}] missing keys: {sorted(missing)}"
    profile = raw["profile"]
    if not isinstance(profile, dict):
        return None, f"item[{index}].profile is not an object"
    pmissing = REQUIRED_PROFILE_KEYS - profile.keys()
    if pmissing:
        return None, f"item[{index}].profile missing keys: {sorted(pmissing)}"
    expect = raw["expect"]
    if not isinstance(expect, dict) or not expect:
        return None, f"item[{index}].expect is empty or not an object"
    if not isinstance(raw["text"], str) or not raw["text"].strip():
        return None, f"item[{index}].text is empty"
    if not isinstance(raw["id"], int):
        return None, f"item[{index}].id is not an int"
    return (
        IntentExample(
            id=raw["id"], profile=dict(profile), text=raw["text"].strip(),
            expect=dict(expect),
        ),
        None,
    )


def load_intents(path: str | Path) -> IntentDataset:
    """Load and validate intents.json without modifying it."""
    path = Path(path)
    raw_bytes = path.read_bytes()
    fingerprint = hashlib.sha256(raw_bytes).hexdigest()

    try:
        data = json.loads(raw_bytes)
    except json.JSONDecodeError as exc:
        report = LoadReport(malformed=[f"JSON parse error: {exc}"])
        return IntentDataset([], report, fingerprint)

    report = LoadReport()
    if not isinstance(data, list):
        report.malformed.append("top-level JSON is not a list")
        return IntentDataset([], report, fingerprint)

    report.total = len(data)
    examples: list[IntentExample] = []
    seen_ids: Counter[int] = Counter()
    seen_texts: Counter[str] = Counter()

    for i, raw in enumerate(data):
        example, error = _validate_item(raw, i)
        if error:
            report.malformed.append(error)
            continue
        assert example is not None
        examples.append(example)
        seen_ids[example.id] += 1
        seen_texts[example.text] += 1
        unknown = set(example.expect) - KNOWN_EXPECT_KEYS
        if unknown:
            report.unknown_expect_keys.extend(
                f"id={example.id}:{k}" for k in sorted(unknown)
            )

    report.valid = len(examples)
    report.duplicate_ids = sorted(i for i, c in seen_ids.items() if c > 1)
    report.duplicates = [
        f"id={i} x{c}" for i, c in seen_ids.items() if c > 1
    ] + [
        f"text={t[:40]!r} x{c}" for t, c in seen_texts.items() if c > 1
    ]
    if report.duplicates:
        report.warnings.append(
            f"{len(report.duplicates)} duplicate id/text group(s) detected "
            "(preserved as-is; dataset is read-only)"
        )
    if report.unknown_expect_keys:
        report.warnings.append("unknown expect keys present — preserved verbatim")
    return IntentDataset(examples, report, fingerprint)


def dataset_stats(dataset: IntentDataset) -> dict:
    """Summary statistics for reporting."""
    expect_key_counts: Counter[str] = Counter()
    for ex in dataset.examples:
        expect_key_counts.update(ex.expect.keys())
    return {
        "total_items": dataset.report.total,
        "valid_items": dataset.report.valid,
        "unique_texts": len({e.text for e in dataset.examples}),
        "unique_profiles": len(
            {json.dumps(e.profile, sort_keys=True) for e in dataset.examples}
        ),
        "expect_key_counts": dict(expect_key_counts),
        "malformed": len(dataset.report.malformed),
        "duplicates": len(dataset.report.duplicates),
        "fingerprint": dataset.fingerprint,
    }


def partition(
    dataset: IntentDataset, seed: int = 42, eval_fraction: float = 1.0
) -> list[IntentExample]:
    """Deterministic evaluation partition.

    Default returns ALL examples (eval_fraction=1.0) ordered by id — the
    README requires >=25 intents end-to-end, so the default run uses the
    full dataset. A smaller fraction selects a stable subset by hashing
    (id, seed) so repeated runs are reproducible and no example is dropped
    silently.
    """
    ordered = sorted(dataset.examples, key=lambda e: e.id)
    if eval_fraction >= 1.0:
        return ordered
    scored = []
    for ex in ordered:
        h = int(hashlib.sha256(f"{seed}:{ex.id}".encode()).hexdigest()[:8], 16)
        scored.append((h / 0xFFFFFFFF, ex))
    scored.sort(key=lambda t: t[0])
    n = max(1, int(len(ordered) * eval_fraction))
    return [ex for _, ex in scored[:n]]
