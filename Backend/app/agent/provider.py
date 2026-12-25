"""Gemini provider abstraction (google-genai SDK).

Wraps `google.genai` with:
- settings-driven model/api_key/timeout
- typed error mapping (never leaks the API key)
- bounded exponential backoff for retryable failures only
- normalized response objects for the orchestrator
"""

import time
from dataclasses import dataclass, field

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from ..core.config import settings
from .exceptions import (
    EmptyModelResponseError,
    InvalidAPIKeyError,
    ModelUnavailableError,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    RateLimitError,
)

# Bounded retry policy: idempotent LLM calls only (the provider call itself
# never mutates user data — tool execution happens outside this class).
_MAX_RETRIES = 2
_BACKOFF_BASE_SECONDS = 1.0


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
    raw_content: object | None = None  # types.Content to replay (thought sigs)


def _usage_dict(usage) -> dict | None:
    if usage is None:
        return None
    return {
        "prompt_tokens": getattr(usage, "prompt_token_count", None),
        "candidates_tokens": getattr(usage, "candidates_token_count", None),
        "thoughts_tokens": getattr(usage, "thoughts_token_count", None),
        "total_tokens": getattr(usage, "total_token_count", None),
    }


class GeminiProvider:
    """Thin, testable wrapper around the official google-genai SDK."""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 timeout: float | None = None, max_retries: int = 3):
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.gemini_model
        self.timeout = timeout if timeout is not None else settings.gemini_timeout_seconds
        self.max_retries = max_retries
        self._client = None

    # -- client lifecycle -------------------------------------------------

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise ProviderNotConfiguredError("GEMINI_API_KEY is not configured")
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    # -- error mapping ----------------------------------------------------

    @staticmethod
    def _map_error(exc: Exception) -> ProviderError:
        """Map google-genai exceptions to typed agent errors.

        The API key is never included in messages — SDK errors can echo
        request details, so only status/code are surfaced.
        """
        code = getattr(exc, "code", None)
        status = getattr(exc, "status", None)
        name = type(exc).__name__

        if name in ("APITimeoutError", "TimeoutError") or "timeout" in name.lower():
            return ProviderTimeoutError()
        if isinstance(exc, genai_errors.APIError) or code is not None:
            try:
                code_int = int(code)
            except (TypeError, ValueError):
                code_int = 0
            if code_int in (401, 403) or status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
                return InvalidAPIKeyError("Gemini rejected the API key")
            if code_int == 400:
                return InvalidAPIKeyError(
                    "Gemini returned HTTP 400 (invalid request or API key)"
                )
            if code_int == 404 or status == "NOT_FOUND":
                return ModelUnavailableError(
                    f"Gemini model '{settings.gemini_model}' is unavailable"
                )
            if code_int == 429 or status == "RESOURCE_EXHAUSTED":
                return RateLimitError()
            if code_int >= 500:
                return ProviderUnavailableError(f"Gemini HTTP {code_int}")
        # network-level failures
        if name in ("APIConnectionError", "ClientError", "ServerError"):
            return ProviderUnavailableError(f"Gemini connection error ({name})")
        return ProviderError(f"Gemini request failed ({name})")

    # -- public API ---------------------------------------------------------

    def generate(
        self,
        contents: list,
        tools: list | None = None,
        system_instruction: str | None = None,
        max_output_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> ModelTurn:
        """One model call. Retries only retryable errors, bounded."""
        client = self._get_client()
        config_kwargs = {
            "max_output_tokens": max_output_tokens,
            "temperature": temperature,
            "http_options": types.HttpOptions(timeout=int(self.timeout * 1000)),
        }
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if tools:
            config_kwargs["tools"] = tools
        config = types.GenerateContentConfig(**config_kwargs)

        attempt = 0
        while True:
            try:
                response = client.models.generate_content(
                    model=self.model, contents=contents, config=config
                )
                return self._normalize(response)
            except ProviderError:
                raise
            except Exception as exc:
                mapped = self._map_error(exc)
                if mapped.retryable and attempt < self.max_retries:
                    attempt += 1
                    if isinstance(mapped, RateLimitError):
                        # RPM quotas reset per-minute — wait long enough to
                        # matter (bounded: 10s, 20s, 30s across retries)
                        delay = min(60.0, 10.0 * attempt)
                    else:
                        delay = _BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    time.sleep(delay)
                    continue
                raise mapped from None

    @staticmethod
    def _normalize(response) -> ModelTurn:
        turn = ModelTurn(usage=_usage_dict(getattr(response, "usage_metadata", None)))
        candidates = getattr(response, "candidates", None) or []
        if not candidates:
            raise EmptyModelResponseError("Gemini returned no candidates")
        candidate = candidates[0]
        finish = getattr(candidate, "finish_reason", None)
        turn.finish_reason = str(finish) if finish is not None else None
        content = getattr(candidate, "content", None)
        if content is None:
            raise EmptyModelResponseError("Gemini returned empty content")
        turn.raw_content = content

        texts, calls = [], []
        for part in getattr(content, "parts", None) or []:
            # thinking-model parts (thought=True) carry no user-facing text
            if getattr(part, "thought", False):
                continue
            if getattr(part, "text", None):
                texts.append(part.text)
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", None):
                args = getattr(fc, "args", None) or {}
                calls.append(FunctionCall(
                    name=fc.name,
                    args=dict(args),
                    call_id=getattr(fc, "id", None),
                ))
        turn.text = "".join(texts).strip()
        turn.function_calls = calls

        # MAX_TOKENS with no usable output is a provider-level failure worth
        # surfacing; a truncated-but-present answer is returned as-is.
        if turn.finish_reason == "FinishReason.MAX_TOKENS" and not turn.text and not calls:
            raise EmptyModelResponseError("Gemini hit MAX_TOKENS with no output")
        if not turn.text and not calls:
            raise EmptyModelResponseError("Gemini returned an empty response")
        return turn

    # -- diagnostics --------------------------------------------------------

    def ping(self) -> dict:
        """Lightweight connectivity check for the health endpoint.

        Returns status only — never includes the API key or raw responses.
        """
        if not self.configured:
            return {"provider": "gemini", "configured": False, "reachable": False}
        try:
            client = self._get_client()
            # fetch just this model — one request, validates key + model name
            client.models.get(model=self.model)
            return {
                "provider": "gemini",
                "configured": True,
                "reachable": True,
                "model": self.model,
            }
        except Exception as exc:
            mapped = self._map_error(exc)
            return {
                "provider": "gemini",
                "configured": True,
                "reachable": False,
                "model": self.model,
                "error": type(mapped).__name__,
            }
