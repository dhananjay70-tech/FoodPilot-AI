"""Provider contract and the normalized response every provider returns."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class FunctionCall:
    name: str
    args: dict
    call_id: str | None = None


@dataclass
class ModelTurn:
    """Normalized model response."""

    text: str = ""
    function_calls: list[FunctionCall] = field(default_factory=list)
    finish_reason: str | None = None
    usage: dict | None = None
    # google-genai Content: the common history format all providers use
    raw_content: object | None = None
    provider: str | None = None


class ChatProvider(Protocol):
    """`contents` are google-genai Content turns, `tools` google-genai Tools.

    Failures must be raised as `ProviderError` subclasses whose messages
    carry no secrets or raw upstream bodies.
    """

    name: str
    label: str
    model: str

    @property
    def configured(self) -> bool: ...

    def generate(self, contents: list, tools: list | None = None,
                 system_instruction: str | None = None,
                 max_output_tokens: int = 2048,
                 temperature: float = 0.3) -> ModelTurn: ...


def is_set(value: str | None) -> bool:
    """True only for a real value — not blank and not a template placeholder."""
    text = (value or "").strip()
    if not text or text.startswith("<"):
        return False
    return not text.lower().startswith(("your_", "your-", "changeme", "replace"))
