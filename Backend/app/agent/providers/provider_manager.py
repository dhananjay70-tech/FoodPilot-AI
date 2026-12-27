"""Ordered provider fallback with a simple circuit breaker.

Priority: Gemini -> Groq -> OpenRouter -> Cloudflare. Only model calls are
handled here; tools run in the orchestrator, so tool errors and guardrail
rejections can never trigger a provider switch.

State is per process and resets on restart.
"""

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from ...core.config import settings
from ..exceptions import (
    AllProvidersFailedError,
    EmptyModelResponseError,
    ProviderError,
    RateLimitError,
)
from ..provider import GeminiProvider
from .base import ChatProvider, ModelTurn, is_set
from .cloudflare_provider import CloudflareProvider
from .groq_provider import GroqProvider
from .openrouter_provider import OpenRouterProvider

logger = logging.getLogger("foodpilot_agent.providers")

# wait in place only when the provider asks for a short pause
_MAX_INLINE_WAIT_SECONDS = 5.0
# longest wait for a rate-limited provider when no other one can answer
# (per-minute token limits reset within this)
_MAX_LAST_RESORT_WAIT_SECONDS = 60.0
# cooldown for a rate limit that came without a retry delay
_RATE_LIMIT_COOLDOWN_SECONDS = 60.0
# temporary errors in a row before the provider is rested
_TEMPORARY_FAILURE_THRESHOLD = 2


@dataclass
class _State:
    cooldown_until: float = 0.0
    cooldown_reason: str | None = None
    last_failure: str | None = None
    last_failure_at: str | None = None
    temporary_failures: int = 0
    latency_ms: int | None = None


def build_providers() -> list[ChatProvider]:
    """All providers in priority order, configured or not."""
    timeout = settings.ai_provider_timeout_seconds
    gemini_key = settings.gemini_api_key.strip()
    return [
        GeminiProvider(api_key=gemini_key if is_set(gemini_key) else "",
                       timeout=timeout, max_retries=0),
        GroqProvider(settings.groq_api_key, settings.groq_model, timeout),
        OpenRouterProvider(settings.openrouter_api_key,
                           settings.openrouter_model, timeout),
        CloudflareProvider(settings.cloudflare_account_id,
                           settings.cloudflare_api_token,
                           settings.cloudflare_model, timeout),
    ]


class ProviderManager:
    """Has the same `generate()` signature as a single provider."""

    def __init__(self, providers: list | None = None,
                 cooldown_seconds: float | None = None,
                 fallback_enabled: bool | None = None,
                 clock=time.monotonic, sleep=time.sleep):
        self.providers = providers if providers is not None else build_providers()
        self.cooldown_seconds = (
            settings.ai_provider_cooldown_seconds
            if cooldown_seconds is None else cooldown_seconds)
        self.fallback_enabled = (
            settings.ai_fallback_enabled
            if fallback_enabled is None else fallback_enabled)
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._state = {p.name: _State() for p in self.providers}
        self.last_successful: str | None = None

    def chain(self) -> list:
        """Configured providers that may be used, in priority order."""
        ready = [p for p in self.providers if p.configured]
        return ready if self.fallback_enabled else ready[:1]

    def _cooling(self, name: str) -> float:
        with self._lock:
            return max(0.0, self._state[name].cooldown_until - self._clock())

    def generate(self, contents: list, tools: list | None = None,
                 system_instruction: str | None = None,
                 max_output_tokens: int = 2048,
                 temperature: float = 0.3) -> ModelTurn:
        candidates = [p for p in self.chain() if not self._cooling(p.name)]
        for index, provider in enumerate(candidates):
            waited = retried = False
            while True:
                started = self._clock()
                try:
                    turn = provider.generate(
                        contents=contents, tools=tools,
                        system_instruction=system_instruction,
                        max_output_tokens=max_output_tokens,
                        temperature=temperature)
                except ProviderError as exc:
                    if (not waited and isinstance(exc, RateLimitError)
                            and exc.retry_after is not None
                            and exc.retry_after <= _MAX_INLINE_WAIT_SECONDS):
                        waited = True
                        self._sleep(max(0.0, exc.retry_after))
                        continue
                    # an unusable reply is usually a one-off
                    if not retried and isinstance(exc, EmptyModelResponseError):
                        retried = True
                        continue
                    self._record_failure(provider, exc)
                    following = (candidates[index + 1].label
                                 if index + 1 < len(candidates) else None)
                    logger.warning(
                        "%s failed (%s) -> %s", provider.label, exc.category,
                        f"switching to {following}" if following
                        else "no provider left")
                    break
                self._record_success(provider, self._clock() - started)
                turn.provider = provider.name
                return turn
        resting = self._soonest_rate_limited()
        if resting:
            wait, provider = resting
            logger.warning("waiting %.0fs for %s rate limit", wait,
                           provider.label)
            self._sleep(wait)
            started = self._clock()
            try:
                turn = provider.generate(
                    contents=contents, tools=tools,
                    system_instruction=system_instruction,
                    max_output_tokens=max_output_tokens,
                    temperature=temperature)
            except ProviderError as exc:
                self._record_failure(provider, exc)
            else:
                self._record_success(provider, self._clock() - started)
                turn.provider = provider.name
                return turn
        elif not candidates:
            logger.warning("no AI provider is configured and out of cooldown")
        raise AllProvidersFailedError()

    def _soonest_rate_limited(self) -> tuple | None:
        """(seconds, provider) for the rate limit that ends soonest, if short."""
        waits = [(self._cooling(p.name), i, p)
                 for i, p in enumerate(self.chain())
                 if self._state[p.name].cooldown_reason == "rate_limited"]
        waits = [w for w in waits if 0 < w[0] <= _MAX_LAST_RESORT_WAIT_SECONDS]
        if not waits:
            return None
        wait, _, provider = min(waits, key=lambda w: w[:2])
        return wait, provider

    def _record_success(self, provider, elapsed: float) -> None:
        with self._lock:
            state = self._state[provider.name]
            state.latency_ms = int(elapsed * 1000)
            state.temporary_failures = 0
            state.cooldown_reason = None
            self.last_successful = provider.name

    def _record_failure(self, provider, exc: ProviderError) -> None:
        category = exc.category
        retry_after = getattr(exc, "retry_after", None) or 0
        with self._lock:
            state = self._state[provider.name]
            state.last_failure = category
            state.last_failure_at = datetime.now(timezone.utc).isoformat()
            cooldown = 0.0
            if category == "quota_exhausted":
                cooldown = max(self.cooldown_seconds, retry_after)
            elif category == "rate_limited":
                cooldown = retry_after or _RATE_LIMIT_COOLDOWN_SECONDS
            elif category in ("authentication", "permission",
                              "model_unavailable"):
                cooldown = self.cooldown_seconds
            elif category in ("unavailable", "timeout"):
                state.temporary_failures += 1
                if state.temporary_failures >= _TEMPORARY_FAILURE_THRESHOLD:
                    cooldown = self.cooldown_seconds
            # bad request / too large / bad reply: specific to this request
            if cooldown:
                state.cooldown_until = self._clock() + cooldown
                state.cooldown_reason = category

    def available(self) -> bool:
        return any(not self._cooling(p.name) for p in self.chain())

    def status(self) -> dict:
        """Diagnostics from recorded state — no external calls, no secrets."""
        usable = {p.name for p in self.chain()}
        rows = []
        for priority, p in enumerate(self.providers, start=1):
            remaining = self._cooling(p.name)
            with self._lock:
                state = self._state[p.name]
                rows.append({
                    "provider": p.name,
                    "priority": priority,
                    "configured": p.configured,
                    "available": p.name in usable and not remaining,
                    "model": p.model or None,
                    "cooldown_remaining_seconds": int(remaining),
                    "cooldown_reason": state.cooldown_reason if remaining else None,
                    "last_failure": state.last_failure,
                    "last_failure_at": state.last_failure_at,
                    "latency_ms": state.latency_ms,
                })
        return {
            "fallback_enabled": self.fallback_enabled,
            "last_successful_provider": self.last_successful,
            "providers": rows,
        }
