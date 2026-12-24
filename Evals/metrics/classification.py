"""Classification metrics: accuracy, precision, recall, F1, per-class, confusion."""

from collections import Counter, defaultdict


def confusion_matrix(pairs: list[tuple[str, str]], labels: list[str] | None = None):
    """pairs = [(expected, predicted)]. Returns {label: {label: count}}."""
    if labels is None:
        labels = sorted({e for e, _ in pairs} | {p for _, p in pairs})
    matrix = {e: {p: 0 for p in labels} for e in labels}
    for expected, predicted in pairs:
        matrix.setdefault(expected, {p: 0 for p in labels})
        matrix[expected][predicted] = matrix[expected].get(predicted, 0) + 1
    return matrix


def classification_metrics(pairs: list[tuple[str, str]]) -> dict:
    """Micro/macro precision, recall, F1 + per-class + accuracy."""
    if not pairs:
        return {"measured": False, "reason": "no cases"}
    labels = sorted({e for e, _ in pairs} | {p for _, p in pairs})
    total = len(pairs)
    correct = sum(1 for e, p in pairs if e == p)

    per_class = {}
    for label in labels:
        tp = sum(1 for e, p in pairs if e == label and p == label)
        fp = sum(1 for e, p in pairs if e != label and p == label)
        fn = sum(1 for e, p in pairs if e == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) else None
        recall = tp / (tp + fn) if (tp + fn) else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None
            and (precision + recall) > 0
            else None
        )
        per_class[label] = {
            "precision": precision, "recall": recall, "f1": f1,
            "support": sum(1 for e, _ in pairs if e == label),
        }

    # macro averages over classes with defined metrics
    def _avg(key):
        vals = [c[key] for c in per_class.values() if c[key] is not None]
        return sum(vals) / len(vals) if vals else None

    return {
        "measured": True,
        "accuracy": correct / total,
        "total": total,
        "correct": correct,
        "macro_precision": _avg("precision"),
        "macro_recall": _avg("recall"),
        "macro_f1": _avg("f1"),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(pairs, labels),
    }


def flag_metrics(results: list[dict]) -> dict:
    """Per-expect-flag pass rates across intent cases."""
    flag_totals: Counter = Counter()
    flag_pass: Counter = Counter()
    for r in results:
        for flag, ok in (r.get("checks") or {}).items():
            flag_totals[flag] += 1
            if ok:
                flag_pass[flag] += 1
    return {
        flag: {
            "passed": flag_pass[flag],
            "total": flag_totals[flag],
            "rate": flag_pass[flag] / flag_totals[flag] if flag_totals[flag] else None,
        }
        for flag in sorted(flag_totals)
    }
