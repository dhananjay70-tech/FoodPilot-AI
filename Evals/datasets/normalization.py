"""Normalization of raw dataset records into evaluation cases."""

from dataclasses import dataclass, field

from .loader import IntentExample


@dataclass
class EvaluationCase:
    """A single evaluation case (from intents.json or a scenario file)."""

    case_id: str
    source: str  # "intents.json" | scenario file name
    kind: str  # "intent" | "scenario"
    input_text: str
    profile: dict = field(default_factory=dict)
    expected: dict = field(default_factory=dict)  # expect flags / scenario spec
    turns: list[dict] = field(default_factory=list)  # multi-turn scenarios


def intent_to_case(example: IntentExample) -> EvaluationCase:
    return EvaluationCase(
        case_id=f"intent-{example.id}",
        source="intents.json",
        kind="intent",
        input_text=example.text,
        profile=dict(example.profile),
        expected=dict(example.expect),
    )
