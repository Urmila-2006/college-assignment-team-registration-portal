"""Import student nominal roll Excel records into the configured PostgreSQL database."""

from __future__ import annotations

from pathlib import Path
import sys

from app.database import SessionLocal, verify_database_connection
from app.seed import ensure_seed_data
from app.services.student_import_service import import_students_from_file

DEFAULT_EXCEL_PATH = (
    Path(__file__).resolve().parent / "data" / "III-II Student Nominal Rolls.xlsx"
)


def main(excel_path: Path | None = None) -> int:
    target_path = excel_path or DEFAULT_EXCEL_PATH
    if not target_path.exists():
        print(f"ERROR: Excel file not found at {target_path}")
        return 1

    db_status = verify_database_connection()
    if not db_status["connected"] or db_status["missing_tables"]:
        print("ERROR: Database is not ready for import.")
        print(db_status["message"])
        return 1

    raw_bytes = target_path.read_bytes()

    with SessionLocal() as db:
        try:
            ensure_seed_data(db)
            summary = import_students_from_file(
                db=db,
                filename=target_path.name,
                file_bytes=raw_bytes,
            )
        except Exception as exc:
            db.rollback()
            print(f"ERROR: Import failed and transaction was rolled back ({type(exc).__name__}: {exc})")
            return 1

    print("=== Student Nominal Roll Import Summary ===")
    print(f"Source file       : {target_path.name}")
    print(f"Total rows read   : {summary.total_rows}")
    print(f"Inserted records  : {summary.imported_count}")
    print(f"Updated records   : {summary.updated_count}")
    print(f"Skipped records   : {summary.skipped_count}")
    print(f"Failed records    : {summary.failed_count}")
    print(f"Group A (Green)   : {summary.group_a_count}")
    print(f"Group B (Orange)  : {summary.group_b_count}")

    if summary.errors:
        print("Row errors:")
        for err in summary.errors:
            print(
                f"  - Row {err.row_number} ({err.registration_number or 'N/A'}): {err.error}"
            )

    return 0 if summary.failed_count == 0 else 1


if __name__ == "__main__":
    arg_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    raise SystemExit(main(arg_path))
