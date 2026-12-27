import httpx

from .base import is_set
from .openai_compatible import OpenAICompatibleProvider


class CloudflareProvider(OpenAICompatibleProvider):
    """Workers AI through its OpenAI-compatible endpoint."""

    name = "cloudflare"
    label = "Cloudflare"

    def __init__(self, account_id: str | None, api_key: str | None,
                 model: str | None, timeout: float = 25.0,
                 client: httpx.Client | None = None):
        super().__init__(api_key, model, timeout, client)
        self.account_id = (account_id or "").strip()

    @property
    def configured(self) -> bool:
        return is_set(self.account_id) and super().configured

    @property
    def url(self) -> str:
        return ("https://api.cloudflare.com/client/v4/accounts/"
                f"{self.account_id}/ai/v1/chat/completions")
