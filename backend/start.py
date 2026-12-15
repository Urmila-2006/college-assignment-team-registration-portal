"""Production launcher for Railway and container deployments.

Runs Alembic database migrations when DATABASE_URL is configured (with brief
cold-start retries for internal Railway DNS), then starts Uvicorn bound to
0.0.0.0 on the platform-assigned PORT.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time

from dotenv import load_dotenv
import uvicorn

BACKEND_DIR = Path(__file__).resolve().parent
MIGRATION_MAX_ATTEMPTS = 3
MIGRATION_RETRY_DELAY_SECONDS = 2


def _has_configured_database_url() -> bool:
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv(BACKEND_DIR.parent / ".env")
    return bool((os.getenv("DATABASE_URL") or "").strip())


def _run_migrations_with_retry() -> None:
    for attempt in range(1, MIGRATION_MAX_ATTEMPTS + 1):
        print(
            f"Applying Alembic database migrations (attempt {attempt}/{MIGRATION_MAX_ATTEMPTS})...",
            flush=True,
        )
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            check=False,
        )
        if result.returncode == 0:
            print("Alembic migrations applied successfully.", flush=True)
            return
        if attempt < MIGRATION_MAX_ATTEMPTS:
            print(
                f"Migration attempt {attempt} failed (exit={result.returncode}); "
                f"retrying in {MIGRATION_RETRY_DELAY_SECONDS}s...",
                flush=True,
            )
            time.sleep(MIGRATION_RETRY_DELAY_SECONDS)

    raise SystemExit(result.returncode)


def main() -> None:
    os.chdir(BACKEND_DIR)

    on_railway = bool(
        os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID")
    )
    run_migrations = (os.getenv("RUN_MIGRATIONS_ON_START") or "true").strip().lower()
    has_db_url = _has_configured_database_url()

    if run_migrations in ("1", "true", "yes", "on"):
        if on_railway and not has_db_url:
            print(
                "[STARTUP ERROR] DATABASE_URL is not set in Railway Variables. "
                "Add DATABASE_URL=${{Postgres.DATABASE_URL}} in your Backend service Variables tab. "
                "Skipping migrations and starting API in degraded mode so /health reports diagnostics.",
                flush=True,
            )
        else:
            _run_migrations_with_retry()

    port_raw = (os.getenv("PORT") or "8000").strip()
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid PORT value: {port_raw!r}") from exc

    print(f"Starting Uvicorn on 0.0.0.0:{port}...", flush=True)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
