"""Typed agent errors."""


class AgentError(Exception):
    """Base class for agent failures."""


class ProviderNotConfiguredError(AgentError):
    """Gemini API key is missing."""


class ProviderError(AgentError):
    """Base class for Gemini provider failures."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class InvalidAPIKeyError(ProviderError):
    """HTTP 400/401/403 — bad or rejected credentials."""


class ModelUnavailableError(ProviderError):
    """HTTP 404 — configured model does not exist / is delisted."""


class RateLimitError(ProviderError):
    """HTTP 429 RESOURCE_EXHAUSTED."""

    def __init__(self, message: str = "Gemini rate limit exceeded"):
        super().__init__(message, retryable=True)


class ProviderUnavailableError(ProviderError):
    """HTTP 5xx or connection failure."""

    def __init__(self, message: str = "Gemini provider unavailable"):
        super().__init__(message, retryable=True)


class ProviderTimeoutError(ProviderError):
    """Request exceeded the configured timeout."""

    def __init__(self, message: str = "Gemini request timed out"):
        super().__init__(message, retryable=True)


class EmptyModelResponseError(ProviderError):
    """Model returned no usable content (empty parts / MAX_TOKENS)."""
