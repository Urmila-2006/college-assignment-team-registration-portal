from functools import lru_cache
import os
from pathlib import Path
import ssl
from typing import List

from dotenv import load_dotenv
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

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

    DATABASE_URL: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DATABASE_URL", "DATABASE_PRIVATE_URL", "POSTGRES_URL"
        ),
    )
    JWT_SECRET_KEY: str = Field(
        default="dev-only-change-in-production-secret-key-32-chars-min",
        validation_alias=AliasChoices("JWT_SECRET_KEY", "JWT_SECRET"),
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ENVIRONMENT: str = "development"
    ENABLE_API_DOCS: bool = True
    PORT: int = 8000
    AUTO_SEED_ON_STARTUP: bool = True
    STUDENT_DATA_DIR: str = str(BACKEND_DIR / "data")
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = ""
    CLIENT_URL: str = ""
    FRONTEND_URL: str = ""
    CORS_ORIGIN: str = ""
    CORS_ORIGINS: str = ""
    CORS_ALLOWED_ORIGINS: str = ""
    CORS_ORIGIN_REGEX: str = ""

    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_EMAIL: str = "admin@college.edu"
    DEFAULT_ADMIN_FULL_NAME: str = "Portal Administrator"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@Portal2026"

    # Database Connection Pooling & Timeouts (safe within PostgreSQL max_connections=100)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 15
    DB_POOL_TIMEOUT: int = 15
    DB_POOL_RECYCLE: int = 120
    DB_CONNECT_TIMEOUT_SECONDS: int = 10
    DB_STATEMENT_TIMEOUT_MS: int = 15000

    # Concurrency & Runtime Workers
    WEB_CONCURRENCY: int = 1
    ANYIO_THREAD_TOKENS: int = 100

    # Caching (Redis when REDIS_URL is set, otherwise bounded in-process TTL cache)
    CACHE_ENABLED: bool = True
    CACHE_PORTAL_STATUS_TTL_SECONDS: int = 15
    CACHE_ADMIN_STATS_TTL_SECONDS: int = 10

    # Rate Limiting (uses Redis when REDIS_URL is set; memory/PostgreSQL fallback)
    REDIS_URL: str = ""
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_BACKEND: str = "auto"  # auto | redis | postgres | memory
    RATE_LIMIT_STUDENT_LOGIN_PER_MIN: int = 10
    RATE_LIMIT_STUDENT_LOGIN_IP_PER_MIN: int = 600
    RATE_LIMIT_ADMIN_LOGIN_PER_MIN: int = 5
    RATE_LIMIT_SUBMIT_TEAM_PER_MIN: int = 5
    RATE_LIMIT_LOOKUP_PER_MIN: int = 60
    RATE_LIMIT_GENERAL_USER_PER_MIN: int = 120
    RATE_LIMIT_ADMIN_REPORTS_PER_MIN: int = 5
    RATE_LIMIT_ADMIN_SERVER_PER_MIN: int = 10

    # Resend HTTPS API Email Configuration (read from environment variables; never hardcode credentials)
    RESEND_API_KEY: str = ""
    RESEND_FROM_EMAIL: str = ""
    RESEND_FROM: str = ""
    RESEND_FROM_NAME: str = "Assignment Team Registration Portal"
    RESEND_REPLY_TO: str = ""
    RESEND_WEBHOOK_SECRET: str = ""
    RESEND_TIMEOUT_SECONDS: int = 15
    EMAIL_TIMEOUT_SECONDS: int = 15
    EMAIL_MAX_RETRIES: int = 3
    EMAIL_AUTO_SEND_ENABLED: bool = True
    EMAIL_FROM: str = ""
    EMAIL_ENCRYPTION_KEY: str = ""

    # Railway Server Management (keep credentials strictly in backend env vars)
    RAILWAY_API_TOKEN: str = ""
    RAILWAY_PROJECT_ID: str = ""
    RAILWAY_ENVIRONMENT_ID: str = ""
    RAILWAY_SERVICE_ID: str = ""
    RAILWAY_POSTGRES_SERVICE_ID: str = ""
    SERVER_CONTROLLER_URL: str = ""
    SERVER_CONTROLLER_SECRET: str = ""

    def _raw_database_url(self) -> str:
        raw = self.DATABASE_URL.strip()
        if raw:
            return raw
        if self.is_production:
            raise RuntimeError(
                "DATABASE_URL is not configured in production. "
                "Set DATABASE_URL=${{Postgres.DATABASE_URL}} in your Railway Backend service Variables."
            )
        return "postgresql+pg8000://postgres:postgres@localhost:5432/college_team_portal"

    def validate_database_config(self) -> URL:
        raw = self._raw_database_url()
        parsed = make_url(raw)
        host = (parsed.host or "").strip().lower()
        if self.is_production and host in (
            "",
            "localhost",
            "127.0.0.1",
            "::1",
            "0.0.0.0",
        ):
            raise RuntimeError(
                f"Invalid production database host ({host or 'empty'}). "
                "Do not use localhost in Railway; set DATABASE_URL=${{Postgres.DATABASE_URL}}."
            )
        return parsed

    @property
    def sqlalchemy_database_url(self) -> URL:
        parsed = self.validate_database_config()
        driver = parsed.drivername.lower()
        if driver in ("postgres", "postgresql", "postgresql+psycopg2", "postgresql+psycopg"):
            driver = "postgresql+pg8000"
        filtered_query = {
            k: v
            for k, v in parsed.query.items()
            if k.lower() not in ("sslmode", "channel_binding")
        }
        return parsed.set(drivername=driver, query=filtered_query)

    @property
    def sqlalchemy_connect_args(self) -> dict:
        parsed = make_url(self._raw_database_url())
        query_params = {k.lower(): str(v).lower() for k, v in parsed.query.items()}
        sslmode = query_params.get("sslmode", "")
        connect_args: dict = {}
        if str(parsed.drivername).lower().startswith("postgresql"):
            connect_args["timeout"] = max(2, int(self.DB_CONNECT_TIMEOUT_SECONDS))
        if sslmode in ("verify-ca", "verify-full"):
            connect_args["ssl_context"] = ssl.create_default_context()
        elif sslmode == "require":
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            connect_args["ssl_context"] = ctx
        return connect_args

    @property
    def safe_database_target(self) -> str:
        try:
            parsed = make_url(self._raw_database_url())
            host = parsed.host or "unknown-host"
            port = parsed.port or 5432
            db_name = parsed.database or "unknown-db"
            user = parsed.username or "unknown-user"
            return f"{host}:{port}/{db_name} (user={user})"
        except Exception:
            return "unconfigured-database"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production" or bool(
            os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID")
        )

    @property
    def student_data_dir_path(self) -> Path:
        raw = (self.STUDENT_DATA_DIR or "").strip()
        if not raw:
            return BACKEND_DIR / "data"
        p = Path(raw)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        return p

    @property
    def resolved_cookie_secure(self) -> bool:
        return bool(self.COOKIE_SECURE or os.getenv("RAILWAY_ENVIRONMENT"))

    @property
    def resolved_cookie_samesite(self) -> str:
        val = self.COOKIE_SAMESITE.strip().lower()
        if val in ("lax", "strict", "none"):
            return val
        return "none" if self.resolved_cookie_secure else "lax"

    @property
    def cors_origins_list(self) -> List[str]:
        raw_items: list[str] = []
        for source in (
            self.CORS_ORIGIN,
            self.CORS_ORIGINS,
            self.CORS_ALLOWED_ORIGINS,
            self.CLIENT_URL,
            self.FRONTEND_URL,
        ):
            if source.strip():
                raw_items.extend(source.split(","))

        if self.is_production:
            raw_items.append("https://rgmcseassignment.up.railway.app")
        else:
            raw_items.extend([
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "https://rgmcseassignment.up.railway.app",
            ])

        seen: list[str] = []
        for item in raw_items:
            normalized = item.strip().rstrip("/")
            if not normalized or normalized == "*":
                continue
            if "://" not in normalized:
                scheme = (
                    "http://"
                    if normalized.startswith(("localhost", "127.0.0.1"))
                    else "https://"
                )
                normalized = f"{scheme}{normalized}"
            if self.is_production and (
                "://localhost" in normalized.lower()
                or "://127.0.0.1" in normalized.lower()
            ):
                continue
            if normalized not in seen:
                seen.append(normalized)
        return seen


@lru_cache
def get_settings() -> Settings:
    return Settings()
