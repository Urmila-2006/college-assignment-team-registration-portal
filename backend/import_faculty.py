"""Idempotent CLI importer for the CSE Faculty Subject Allocation Excel workbook."""

from __future__ import annotations

import os
from pathlib import Path
import sys

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(BACKEND_DIR.parent / ".env")

from app.database import SessionLocal
from app.services.faculty_import_service import import_faculty_from_excel


def main() -> None:
    if len(sys.argv) < 2:
        default_path = BACKEND_DIR / "data" / "AY 2026-27 - II Semester - CSE - Subject Allocation_v2.xlsx"
        target = default_path
    else:
        target = Path(sys.argv[1])

    if not target.exists():
        print(f"Faculty Excel file not found: {target}")
        raise SystemExit(1)

    content = target.read_bytes()
    with SessionLocal() as db:
        result = import_faculty_from_excel(db, content)
    print(
        f"Imported={result.imported_count}, Updated={result.updated_count}, "
        f"Skipped={result.skipped_count}, TotalRead={result.total_rows_read}, "
        f"PendingSerials={result.missing_serial_numbers}, Errors={result.errors}"
    )


if __name__ == "__main__":
    main()
