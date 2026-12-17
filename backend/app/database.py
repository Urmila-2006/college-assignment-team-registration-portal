from collections.abc import Generator
import time

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

REQUIRED_TABLES = (
    "students",
    "teams",
    "team_members",
    "team_counters",
    "admins",
    "terms_acceptance",
    "faculties",
    "faculty_subject_allocations",
    "faculty_team_allocations",
    "allocation_history",
    "faculty_audit_logs",
    "student_import_logs",
)

engine = create_engine(
    settings.sqlalchemy_database_url,
    connect_args=settings.sqlalchemy_connect_args,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    future=True,
)


@event.listens_for(engine, "connect")
def _configure_pg_connection(dbapi_connection, _connection_record) -> None:
    if engine.dialect.name == "postgresql" and settings.DB_STATEMENT_TIMEOUT_MS > 0:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(
                f"SET statement_timeout = {int(settings.DB_STATEMENT_TIMEOUT_MS)}"
            )
        finally:
            cursor.close()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


class Base(DeclarativeBase):
    pass


def import_all_models() -> None:
    """Ensure all SQLAlchemy models are registered on Base.metadata."""
    import app.models  # noqa: F401


_SCHEMA_CHECK_TTL_SECONDS = 30.0
_last_schema_ok_at: float = 0.0
_last_schema_missing: list[str] = list(REQUIRED_TABLES)


def verify_database_connection() -> dict:
    """Check PostgreSQL connectivity (live SELECT 1) and required tables without exposing credentials."""
    global _last_schema_ok_at, _last_schema_missing
    import_all_models()
    target = settings.safe_database_target
    now = time.monotonic()
    need_schema_check = (now - _last_schema_ok_at) >= _SCHEMA_CHECK_TTL_SECONDS or bool(
        _last_schema_missing
    )
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            if need_schema_check:
                if engine.dialect.name == "sqlite":
                    rows = conn.execute(
                        text("SELECT name FROM sqlite_master WHERE type='table'")
                    ).fetchall()
                else:
                    rows = conn.execute(
                        text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                    ).fetchall()
                existing_tables = {row[0] for row in rows}
                _last_schema_missing = [
                    t for t in REQUIRED_TABLES if t not in existing_tables
                ]
                _last_schema_ok_at = now if not _last_schema_missing else 0.0
            missing = list(_last_schema_missing)
    except Exception as exc:
        msg = str(exc)
        if "10061" in msg or "Connection refused" in msg or "Can't create a connection" in msg:
            hint = (
                f"Cannot reach PostgreSQL at {target}. "
                "Verify PostgreSQL is running and backend/.env DATABASE_URL host/port are correct."
            )
        elif "3D000" in msg or "does not exist" in msg:
            hint = f"Target PostgreSQL database at {target} does not exist. Create it before running migrations."
        elif "28P01" in msg or "password authentication failed" in msg:
            hint = f"PostgreSQL authentication failed for {target}. Check username/password in backend/.env."
        else:
            hint = f"Database connection failed for {target}: {type(exc).__name__}"
        return {
            "connected": False,
            "target": target,
            "missing_tables": list(REQUIRED_TABLES),
            "message": hint,
        }

    if missing:
        return {
            "connected": True,
            "target": target,
            "missing_tables": missing,
            "message": (
                f"Connected to PostgreSQL at {target}, but missing tables: {', '.join(missing)}. "
                "Run 'python -m alembic upgrade head' in backend/."
            ),
        }

    return {
        "connected": True,
        "target": target,
        "missing_tables": [],
        "message": f"Connected to PostgreSQL at {target}; all required tables verified.",
    }


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def dispose_engine() -> None:
    engine.dispose()
