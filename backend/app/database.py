from collections.abc import Generator

from sqlalchemy import create_engine, text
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


def verify_database_connection() -> dict:
    """Check PostgreSQL connectivity and verify required tables without exposing credentials."""
    import_all_models()
    target = settings.safe_database_target
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            rows = conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            ).fetchall()
            existing_tables = {row[0] for row in rows}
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

    missing = [t for t in REQUIRED_TABLES if t not in existing_tables]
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
