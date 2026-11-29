"""
VestiAI Backend - Application Configuration
"""
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repo root and api root for .env discovery
API_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = API_DIR.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "dev-secret-key-change-in-production"
    APP_NAME: str = "VestiAI"
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"

    # Database (defaults to local SQLite in dev if Postgres is not configured)
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(API_DIR / 'vestiai.db').as_posix()}"
    DATABASE_URL_SYNC: str = f"sqlite:///{(API_DIR / 'vestiai.db').as_posix()}"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_ENABLED: bool = False

    # AI Virtual Try-On Provider (franciszzj/Leffa)
    # "auto" -> routes to connected Kaggle/Colab Leffa GPU Worker
    AI_PROVIDER: str = "auto"
    ALLOW_MOCK_PROVIDER: bool = False

    # External Leffa GPU Worker URL (Cloudflare Tunnel / HTTPS)
    REMOTE_GPU_URL: str = ""
    REMOTE_GPU_TOKEN: str = ""

    # Cloudflare R2
    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = "vestiai"
    R2_ENDPOINT_URL: str = ""

    # Authentication
    AUTH_SECRET: str = "dev-auth-secret-change-in-production"
    AUTH_ALGORITHM: str = "HS256"
    AUTH_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours in dev
    AUTH_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Monitoring
    SENTRY_DSN: Optional[str] = None
    LOG_LEVEL: str = "INFO"

    # Upload Limits
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_IMAGE_TYPES: str = "image/jpeg,image/png,image/webp"

    # Rate Limiting
    RATE_LIMIT_GENERATIONS_PER_HOUR: int = 20
    RATE_LIMIT_UPLOADS_PER_HOUR: int = 60

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def allowed_image_types_list(self) -> list[str]:
        return [t.strip() for t in self.ALLOWED_IMAGE_TYPES.split(",")]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def remote_gpu_configured(self) -> bool:
        return bool(self.REMOTE_GPU_URL and self.REMOTE_GPU_URL != "replace_me")

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), str(API_DIR / ".env")],
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
