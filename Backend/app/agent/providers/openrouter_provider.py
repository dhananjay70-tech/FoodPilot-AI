from .openai_compatible import OpenAICompatibleProvider


class OpenRouterProvider(OpenAICompatibleProvider):
    name = "openrouter"
    label = "OpenRouter"

    @property
    def url(self) -> str:
        return "https://openrouter.ai/api/v1/chat/completions"

    def _payload_extras(self, has_tools: bool) -> dict:
        # route only to upstreams that honor every parameter, tools included
        return {"provider": {"require_parameters": True}} if has_tools else {}
