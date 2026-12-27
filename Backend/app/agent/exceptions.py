"""Typed agent errors."""


class AgentError(Exception):
    """Base class for agent failures."""


class ProviderNotConfiguredError(AgentError):
    """Gemini API key is missing."""


class ProviderError(AgentError):
    """Base class for LLM provider failures."""

    # used by the fallback manager to choose a cooldown
    category = "error"

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class InvalidAPIKeyError(ProviderError):
    """HTTP 400/401/403 — bad or rejected credentials."""

    category = "authentication"


class PermissionDeniedError(InvalidAPIKeyError):
    """HTTP 403 — the key is valid but may not use this model or service."""

    category = "permission"


class ModelUnavailableError(ProviderError):
    """HTTP 404 — configured model does not exist / is delisted."""

    category = "model_unavailable"


class RateLimitError(ProviderError):
    """HTTP 429 RESOURCE_EXHAUSTED — per-minute request rate limit.

    retryable=True, but callers should honor `retry_after` (seconds) when
    the upstream provides it; retries are still bounded by the caller.
    """

    category = "rate_limited"

    def __init__(self, message: str = "Gemini rate limit exceeded",
                 retry_after: float | None = None):
        super().__init__(message, retryable=True)
        self.retry_after = retry_after


class QuotaExhaustedError(ProviderError):
    """HTTP 429 for daily/per-project quota — retrying within the request
    cannot succeed, so this is NOT retryable."""

    category = "quota_exhausted"

    def __init__(self, message: str = "Gemini daily quota exhausted",
                 retry_after: float | None = None):
        super().__init__(message, retryable=False)
        self.retry_after = retry_after


class ProviderUnavailableError(ProviderError):
    """HTTP 5xx or connection failure."""

    category = "unavailable"

    def __init__(self, message: str = "Gemini provider unavailable"):
        super().__init__(message, retryable=True)


class ProviderTimeoutError(ProviderError):
    """Request exceeded the configured timeout."""

    category = "timeout"

    def __init__(self, message: str = "Gemini request timed out"):
        super().__init__(message, retryable=True)


class EmptyModelResponseError(ProviderError):
    """Model returned no usable content (empty parts / MAX_TOKENS)."""

    category = "bad_response"


class ProviderRequestError(ProviderError):
    """The provider refused this particular request (400/413/422)."""

    category = "bad_request"

    def __init__(self, message: str = "Provider refused the request",
                 category: str = "bad_request"):
        super().__init__(message)
        self.category = category


class AllProvidersFailedError(ProviderError):
    """Every configured provider failed or is cooling down."""

    category = "all_failed"

    def __init__(self, message: str = "All AI providers are unavailable"):
        super().__init__(message)
