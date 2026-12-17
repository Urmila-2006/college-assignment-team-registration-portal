"""Production launcher for Railway and container deployments.

Validates database configuration, runs Alembic database migrations (with brief
cold-start retries for internal Railway DNS), and starts Uvicorn bound to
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


def _validate_database_before_start() -> None:
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv(BACKEND_DIR.parent / ".env")
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.config import get_settings

    settings = get_settings()
    settings.validate_database_config()
    print(f"Database target verified: {settings.safe_database_target}", flush=True)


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

    try:
        _validate_database_before_start()
    except RuntimeError as exc:
        print(f"[STARTUP ERROR] {exc}", flush=True)
        raise SystemExit(1) from exc

    _run_migrations_with_retry()

    port_raw = (os.getenv("PORT") or "8000").strip()
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid PORT value: {port_raw!r}") from exc

    workers_raw = (os.getenv("WEB_CONCURRENCY") or os.getenv("UVICORN_WORKERS") or "1").strip()
    try:
        workers = max(1, min(4, int(workers_raw)))
    except ValueError:
        workers = 1

    print(
        f"Starting Uvicorn on 0.0.0.0:{port} (workers={workers})...",
        flush=True,
    )
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        workers=workers,
        backlog=2048,
        timeout_keep_alive=15,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
