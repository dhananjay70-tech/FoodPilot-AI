from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FoodPilot AI API"
    app_env: str = "development"
    debug: bool = True

    database_url: str = ""

    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    frontend_url: str = "http://localhost:5173"

    # Commerce settings
    delivery_fee: float = 40.0
    eta_avg_speed_kmh: float = 20.0
    eta_buffer_minutes: int = 10
    eta_fallback_travel_minutes: int = 20

    # LLM provider (Phase 8 agent — connection verified, not yet wired in)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_timeout_seconds: float = 30.0

    # Agent settings
    agent_max_iterations: int = 12
    agent_max_output_tokens: int = 2048
    agent_history_limit: int = 30
    agent_conversation_ttl_seconds: int = 3600


settings = Settings()
