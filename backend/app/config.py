from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import urlparse

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            str(BACKEND_DIR / ".env"),
            str(ROOT_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = (
        "postgresql+pg8000://postgres:postgres@localhost:5432/college_team_portal"
    )
    JWT_SECRET_KEY: str = "dev-only-change-in-production-secret-key-32-chars-min"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    COOKIE_SECURE: bool = False
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_EMAIL: str = "admin@college.edu"
    DEFAULT_ADMIN_FULL_NAME: str = "Portal Administrator"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@Portal2026"

    # Database Connection Pooling
    DB_POOL_SIZE: int = 15
    DB_MAX_OVERFLOW: int = 25
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Rate Limiting (uses Redis when REDIS_URL is set, otherwise PostgreSQL shared buckets)
    REDIS_URL: str = ""
    RATE_LIMIT_ENABLED: bool = True

    # College SMTP Configuration (read from environment variables; never hardcode credentials)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "Assignment Team Registration Portal"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 15

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+pg8000://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+pg8000://" + url[len("postgresql://") :]
        return url

    @property
    def safe_database_target(self) -> str:
        parsed = urlparse(self.sqlalchemy_database_url)
        host = parsed.hostname or "unknown-host"
        port = parsed.port or 5432
        db_name = parsed.path.lstrip("/") or "unknown-db"
        user = parsed.username or "unknown-user"
        return f"{host}:{port}/{db_name} (user={user})"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
