"""Production launcher for Railway and container deployments.

Runs Alembic database migrations (unless RUN_MIGRATIONS_ON_START=false)
and starts Uvicorn bound to 0.0.0.0 on the platform-assigned PORT.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parent


def main() -> None:
    os.chdir(BACKEND_DIR)

    run_migrations = (os.getenv("RUN_MIGRATIONS_ON_START") or "true").strip().lower()
    if run_migrations in ("1", "true", "yes", "on"):
        print("Applying Alembic database migrations...")
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            check=False,
        )
        if result.returncode != 0:
            raise SystemExit(result.returncode)

    port_raw = (os.getenv("PORT") or "8000").strip()
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid PORT value: {port_raw!r}") from exc

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
