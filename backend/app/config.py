"""Application configuration loaded from environment variables / .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "HireFlow AI"
    ENVIRONMENT: str = "development"

    # Security
    SECRET_KEY: str = "dev-only-change-me-in-env-file-0123456789abcdef"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    JWT_ALGORITHM: str = "HS256"

    # Database
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'hireflow.db').as_posix()}"

    # Uploads
    UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploads")
    MAX_UPLOAD_MB: int = 10

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Default administrator account created on first run (change in .env)
    ADMIN_EMAIL: str = "admin@hireflow.ai"
    ADMIN_PASSWORD: str = "HireFlow@2026"
    AUTO_SEED_SAMPLE_DATA: bool = True

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
