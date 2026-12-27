from .openai_compatible import OpenAICompatibleProvider


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"
    label = "Groq"

    @property
    def url(self) -> str:
        return "https://api.groq.com/openai/v1/chat/completions"
