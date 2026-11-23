"""
VestiAI Backend - Application Configuration
"""
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "dev-secret-key-change-in-production"
    APP_NAME: str = "VestiAI"
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://vestiai:vestiai_dev@localhost:5432/vestiai"
    DATABASE_URL_SYNC: str = "postgresql://vestiai:vestiai_dev@localhost:5432/vestiai"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Decart Lucy Image 2
    DECART_API_KEY: str = ""
    DECART_API_URL: str = "https://api.decart.ai/v1/generate/lucy-image-2"
    DECART_IMAGE_MODEL: str = "lucy-image-2"
    DECART_DEFAULT_RESOLUTION: str = "720p"

    # Cloudflare R2
    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = "vestiai"
    R2_ENDPOINT_URL: str = ""

    # Authentication
    AUTH_SECRET: str = "dev-auth-secret-change-in-production"
    AUTH_ALGORITHM: str = "HS256"
    AUTH_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    AUTH_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Monitoring
    SENTRY_DSN: Optional[str] = None
    LOG_LEVEL: str = "INFO"

    # Upload Limits
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_IMAGE_TYPES: str = "image/jpeg,image/png,image/webp"

    # Rate Limiting
    RATE_LIMIT_GENERATIONS_PER_HOUR: int = 10
    RATE_LIMIT_UPLOADS_PER_HOUR: int = 30

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def allowed_image_types_list(self) -> list[str]:
        return [t.strip() for t in self.ALLOWED_IMAGE_TYPES.split(",")]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()
