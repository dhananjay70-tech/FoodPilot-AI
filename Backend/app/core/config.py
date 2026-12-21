from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FoodPilot AI API"
    app_env: str = "development"
    debug: bool = True

    database_url: str = ""

    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"

    frontend_url: str = "http://localhost:5173"


settings = Settings()
