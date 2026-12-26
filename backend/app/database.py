from collections.abc import Generator
import logging
import time

from sqlalchemy import create_engine, event, inspect, text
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


def ensure_email_schema(target_engine=None) -> None:
    """Idempotently create email tables if missing and add any missing Resend/email columns."""
    eng = target_engine or engine
    import_all_models()
    from app.models import EmailLog, SystemEmailSetting

    try:
        with eng.begin() as conn:
            Base.metadata.create_all(
                bind=conn,
                tables=[EmailLog.__table__, SystemEmailSetting.__table__],
                checkfirst=True,
            )
            insp = inspect(conn)
            tables = set(insp.get_table_names())
            if "email_logs" in tables:
                existing_email_cols = {c["name"] for c in insp.get_columns("email_logs")}
                email_col_ddls = {
                    "primary_provider": "VARCHAR(20) NOT NULL DEFAULT 'RESEND'",
                    "fallback_provider": "VARCHAR(20)",
                    "provider_used": "VARCHAR(20)",
                    "provider_message_id": "VARCHAR(120)",
                    "delivered_at": "TIMESTAMP WITH TIME ZONE" if eng.dialect.name == "postgresql" else "DATETIME",
                    "last_webhook_event_id": "VARCHAR(120)",
                    "last_webhook_event_type": "VARCHAR(50)",
                    "last_webhook_at": "TIMESTAMP WITH TIME ZONE" if eng.dialect.name == "postgresql" else "DATETIME",
                }
                for col_name, ddl in email_col_ddls.items():
                    if col_name not in existing_email_cols:
                        conn.execute(text(f"ALTER TABLE email_logs ADD COLUMN {col_name} {ddl}"))

                if eng.dialect.name == "postgresql":
                    ck_def = conn.execute(
                        text(
                            "SELECT pg_get_constraintdef(c.oid) "
                            "FROM pg_constraint c "
                            "JOIN pg_class t ON c.conrelid = t.oid "
                            "WHERE t.relname = 'email_logs' AND c.conname = 'ck_email_logs_status'"
                        )
                    ).scalar()
                    if ck_def is None or any(
                        s not in ck_def for s in ("SENDING", "ACCEPTED", "DELIVERED")
                    ):
                        if ck_def is not None:
                            conn.execute(
                                text(
                                    "ALTER TABLE email_logs DROP CONSTRAINT ck_email_logs_status"
                                )
                            )
                        conn.execute(
                            text(
                                "ALTER TABLE email_logs ADD CONSTRAINT ck_email_logs_status "
                                "CHECK (status IN ('PENDING', 'SENDING', 'ACCEPTED', 'DELIVERED', 'SENT', 'FAILED'))"
                            )
                        )

            if "system_settings" in tables:
                existing_settings_cols = {
                    c["name"] for c in insp.get_columns("system_settings")
                }
                settings_col_ddls = {
                    "sender_email": "VARCHAR(255)",
                    "sender_name": "VARCHAR(255)",
                    "reply_to_email": "VARCHAR(255)",
                    "resend_api_key_encrypted": "TEXT",
                    "config_status": "VARCHAR(30) NOT NULL DEFAULT 'UNCONFIGURED'",
                }
                for col_name, ddl in settings_col_ddls.items():
                    if col_name not in existing_settings_cols:
                        conn.execute(
                            text(f"ALTER TABLE system_settings ADD COLUMN {col_name} {ddl}")
                        )
    except Exception:
        logging.getLogger(__name__).exception("ensure_email_schema check failed")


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
