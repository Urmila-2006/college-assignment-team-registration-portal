"""Import student nominal roll Excel records into the configured PostgreSQL database.

Supports pre-import PostgreSQL backups, dry-run validation, and transactional
UPSERT keyed by registration_number without modifying existing teams.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from app.database import SessionLocal, verify_database_connection
from app.models import Student, Team, TeamCounter, TeamMember, TermsAcceptance
from app.seed import ensure_seed_data
from app.services.student_import_service import import_students_from_file

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_EXCEL_PATH = BACKEND_DIR / "data" / "III-II_Students_A1-A6.xlsx"
DEFAULT_BACKUP_DIR = BACKEND_DIR / "backups"


def create_database_backup(backup_dir: Path = DEFAULT_BACKUP_DIR) -> Path:
    """Export current students and team registration tables to a local JSON backup."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_file = backup_dir / f"db_backup_{timestamp}.json"

    with SessionLocal() as db:
        payload = {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "students": [
                {
                    "id": s.id,
                    "registration_number": s.registration_number,
                    "name": s.name,
                    "date_of_birth": s.date_of_birth.isoformat(),
                    "password_hash": s.password_hash,
                    "is_password_set": s.is_password_set,
                    "gender": s.gender,
                    "mobile_number": s.mobile_number,
                    "email": s.email,
                    "cgpa": str(s.cgpa) if s.cgpa is not None else None,
                    "section": s.section,
                    "group_name": s.group_name,
                }
                for s in db.query(Student).order_by(Student.id.asc()).all()
            ],
            "teams": [
                {
                    "id": t.id,
                    "team_number": t.team_number,
                    "group_name": t.group_name,
                    "team_size": t.team_size,
                    "leader_student_id": t.leader_student_id,
                    "is_locked": t.is_locked,
                    "submitted_at": t.submitted_at.isoformat(),
                }
                for t in db.query(Team).order_by(Team.id.asc()).all()
            ],
            "team_members": [
                {
                    "id": m.id,
                    "team_id": m.team_id,
                    "student_id": m.student_id,
                    "is_leader": m.is_leader,
                    "member_order": m.member_order,
                    "student_name": m.student_name,
                    "registration_number": m.registration_number,
                    "gender": m.gender,
                    "section": m.section,
                    "group_name": m.group_name,
                }
                for m in db.query(TeamMember).order_by(TeamMember.id.asc()).all()
            ],
            "team_counters": [
                {
                    "group_name": c.group_name,
                    "prefix": c.prefix,
                    "last_number": c.last_number,
                }
                for c in db.query(TeamCounter).all()
            ],
            "terms_acceptance": [
                {
                    "id": ta.id,
                    "team_id": ta.team_id,
                    "leader_student_id": ta.leader_student_id,
                    "accepted": ta.accepted,
                    "confirmation_text": ta.confirmation_text,
                    "accepted_at": ta.accepted_at.isoformat(),
                }
                for ta in db.query(TermsAcceptance).order_by(TermsAcceptance.id.asc()).all()
            ],
        }

    backup_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return backup_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safe student master Excel UPSERT utility")
    parser.add_argument(
        "excel_path",
        nargs="?",
        default=str(DEFAULT_EXCEL_PATH),
        help="Path to the student Excel workbook (.xlsx)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate records and preview counts without modifying PostgreSQL.",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="Skip pre-import JSON backup creation (not recommended for production).",
    )
    args = parser.parse_args(argv)

    target_path = Path(args.excel_path).resolve()
    if not target_path.exists():
        print(f"ERROR: Excel file not found at {target_path}")
        return 1

    db_status = verify_database_connection()
    if not db_status["connected"] or db_status["missing_tables"]:
        print("ERROR: Database is not ready for import.")
        print(db_status["message"])
        return 1

    if not args.dry_run and not args.skip_backup:
        backup_path = create_database_backup()
        print(f"Database backup created: {backup_path.name} ({backup_path.stat().st_size} bytes)")

    raw_bytes = target_path.read_bytes()

    with SessionLocal() as db:
        try:
            if not args.dry_run:
                ensure_seed_data(db)
            summary = import_students_from_file(
                db=db,
                filename=target_path.name,
                file_bytes=raw_bytes,
                dry_run=args.dry_run,
            )
        except Exception as exc:
            db.rollback()
            print(
                f"ERROR: Import failed and transaction was rolled back ({type(exc).__name__}: {exc})"
            )
            return 1

    mode_label = "DRY-RUN VALIDATION" if args.dry_run else "STUDENT MASTER UPSERT"
    print(f"=== {mode_label} SUMMARY ===")
    print(f"Source file       : {target_path.name}")
    print(f"Total rows read   : {summary.total_rows}")
    print(f"Inserted records  : {summary.imported_count}")
    print(f"Updated records   : {summary.updated_count}")
    print(f"Unchanged/Skipped : {summary.skipped_count}")
    print(f"Duplicate records : {summary.duplicate_count}")
    print(f"Invalid records   : {summary.invalid_count}")
    print(f"Failed records    : {summary.failed_count}")
    print(f"Group A (A1-A3)   : {summary.group_a_count}")
    print(f"Group B (A4-A6)   : {summary.group_b_count}")

    if summary.errors:
        print("Row errors:")
        for err in summary.errors:
            print(
                f"  - Row {err.row_number} ({err.registration_number or 'N/A'}): {err.error}"
            )

    return 0 if summary.failed_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
