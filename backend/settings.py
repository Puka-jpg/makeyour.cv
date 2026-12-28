import os

from pydantic import BaseModel, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMProvider(BaseModel):
    base_url: str
    api_key: str
    model: str


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application settings
    ENV: str = "local"
    DEBUG: int = 0

    # Database settings
    DB_URL: str = "postgresql+asyncpg://postgres:password@localhost:5433/resume_builder"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # JWT settings
    JWT_REFRESH_EXPIRATION_MINUTES: int = (
        15 * 24 * 60
    )  # 15 days: int = 15 * 24 * 60  # 15 days
    JWT_ACCESS_EXPIRATION_MINUTES: int = 30  # 15 minutes
    # no default, the app must not start with a guessable secret
    JWT_SECRET: str
    # set in prod: only the frontend proxy knows it, so forwarded ips cannot be forged
    PROXY_SECRET: str = ""

    # Comma separated browser origins allowed to call the API
    FRONTEND_ORIGINS: str = "http://localhost:3000"

    # Limits
    AI_DAILY_LIMIT: int = 5
    # free tiers measured: cloudflare ~60 tailors, 3 groq models ~28 each by tokens
    AI_GLOBAL_DAILY_LIMIT: int = 100
    UPLOAD_MAX_BYTES: int = 5 * 1024 * 1024
    UPLOAD_MAX_PAGES: int = 5

    # AI Settings, any OpenAI-compatible endpoint (Ollama locally, Cloudflare in prod)
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_API_KEY: str = "ollama"
    LLM_MODEL: str = "qwen2.5:3b"
    # gpt-oss reasoning counts against max_tokens; a 2-page CV used up to 8300
    LLM_TIMEOUT_SECONDS: float = 40
    # whole fallback chain, under the frontend proxy's 90s limit
    LLM_TOTAL_SECONDS: float = 80
    LLM_MAX_TOKENS: int = 12000
    # tried in order when the one before is limited or down: json list of
    # {"base_url", "api_key", "model"}; a self-hosted server can go first
    LLM_FALLBACKS: list[LLMProvider] = []

    # Monitoring, empty turns it off (local and tests)
    SENTRY_DSN: str = ""

    # Gunicorn settings
    GUNICORN_WORKERS: int = 1
    GUNICORN_THREADS: int = 8
    GUNICORN_ACCESS_LOG: str = "-"
    GUNICORN_ERROR_LOG: str = "-"

    @field_validator("DEBUG", mode="before")
    @classmethod
    def validate_debug(cls, v: str) -> int:
        if int(v) in [0, 1]:
            return int(v)
        raise ValueError("Debug must be 0 or 1")

    @field_validator("GUNICORN_WORKERS", mode="before")
    @classmethod
    def validate_gunicorn_workers(cls, v: str) -> int:
        if int(v) > 0:
            return int(v)
        raise ValueError("Gunicorn_WORKERS must be a positive integers")

    @field_validator("GUNICORN_THREADS", mode="before")
    @classmethod
    def validate_gunicorn_threads(cls, v: str) -> int:
        if int(v) > 0:
            return int(v)
        raise ValueError("Gunicorn_THREADS works must be a positive integers")

    @property
    def cookie_secure(self) -> bool:
        return self.ENV != "local"

    @property
    def frontend_origins(self) -> list[str]:
        return [o.strip() for o in self.FRONTEND_ORIGINS.split(",") if o.strip()]


settings = Settings()  # type: ignore[call-arg]
