
from functools import lru_cache
from typing import Literal
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL
from pydantic import Field, SecretStr

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    APP_NAME: str = "EvalGuard API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    API_V1_PREFIX: str = "/api/v1"

    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    TEST_POSTGRES_DB: str = "evalguard_test"
    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5433
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["text", "json"] = "text"
    # LLM Provider Configuration
    GEMINI_API_KEY: SecretStr | None = None
    GROQ_API_KEY: SecretStr | None = None
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ]

    # Durable job queue configuration
    JOB_MAX_ATTEMPTS: int = Field(default=3, ge=1, le=10)
    JOB_LEASE_SECONDS: int = Field(default=60, ge=5, le=3600)
    JOB_RETRY_BASE_SECONDS: float = Field(default=5.0, gt=0, le=3600)
    JOB_RETRY_MAX_SECONDS: float = Field(default=300.0, gt=0, le=86400)

    # Background worker pool configuration
    WORKER_CONCURRENCY: int = Field(default=4, ge=1, le=64)
    WORKER_POLL_INTERVAL_SECONDS: float = Field(default=1.0, gt=0, le=60)
    WORKER_SHUTDOWN_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=3600)
    WORKER_ID: str | None = Field(default=None, max_length=100)

    # Authentication (API keys). Disable only for local development.
    AUTH_ENABLED: bool = True

    # Scoring configuration
    EMBEDDING_PROVIDER: Literal["ollama", "gemini"] = "ollama"
    EMBEDDING_MODEL: str = "nomic-embed-text"
    EMBEDDING_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=600)
    JUDGE_MAX_TOKENS: int = Field(default=512, ge=16, le=8192)

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def DATABASE_URL(self) -> URL:

        return URL.create(
            drivername="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB
        )

    # NEW: Separate test database connection URL
    @property
    def TEST_DATABASE_URL(self) -> URL:

        return self.DATABASE_URL.set(
            database=self.TEST_POSTGRES_DB
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
