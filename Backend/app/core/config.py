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

    # Account emails, sent through Gmail with an App Password (never the account
    # password). Blank: codes cannot be sent.
    gmail_address: str = ""
    gmail_app_password: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_timeout_seconds: float = 15.0
    smtp_from_name: str = "FoodPilot AI"
    # For hosts that block SMTP: with all three set, mail goes through the Gmail
    # API (HTTPS) as gmail_address; the App Password is then only a fallback.
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""

    # Email domains that may open a new account. Blank: any.
    auth_allowed_email_domains: str = "gmail.com,googlemail.com"
    otp_expiry_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_sends_per_hour: int = 10
    otp_max_sends_per_day: int = 20
    # across all addresses, kept under Gmail's daily limit of about 500
    otp_max_sends_per_day_total: int = 400

    # Commerce settings
    delivery_fee: float = 40.0
    eta_avg_speed_kmh: float = 20.0
    eta_buffer_minutes: int = 10
    eta_fallback_travel_minutes: int = 20

    # Order tracking. Comma-separated user ids who may assign delivery partners,
    # send rider positions and move orders forward. Empty: nobody.
    delivery_admin_user_ids: str = ""
    osrm_base_url: str = "https://router.project-osrm.org"
    osrm_timeout_seconds: float = 5.0

    # Primary LLM provider
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_timeout_seconds: float = 30.0

    # Fallback providers (used only when key and model are both set)
    groq_api_key: str = ""
    groq_model: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = ""
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_model: str = ""

    # Sarvam: primary speech-to-text and text-to-speech
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_stt_enabled: bool = True
    sarvam_tts_enabled: bool = True
    sarvam_tts_speaker_en: str = "simran_en_customer"
    sarvam_tts_speaker_hi: str = "simran_hi_assistant"
    sarvam_tts_speaker_hinglish: str = "simran_enhi_customer"

    # backup speech-to-text (uses the Groq / Cloudflare credentials above)
    groq_stt_model: str = "whisper-large-v3-turbo"
    cloudflare_stt_model: str = "@cf/openai/whisper-large-v3-turbo"

    ai_fallback_enabled: bool = True
    ai_provider_timeout_seconds: float = 25.0
    ai_provider_cooldown_seconds: float = 300.0
    # comma-separated user ids allowed to read provider diagnostics
    ai_diagnostics_user_ids: str = ""

    # Agent settings
    agent_max_iterations: int = 12
    agent_max_output_tokens: int = 2048
    agent_history_limit: int = 30
    agent_conversation_ttl_seconds: int = 3600


settings = Settings()
