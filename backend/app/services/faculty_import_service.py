from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import re
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Admin, Faculty, FacultyAuditLog, FacultySubjectAllocation
from app.schemas import FacultyImportResponse
from app.services.validation import MOBILE_REGEX, is_valid_email, normalize_email, normalize_mobile, normalize_name

FACULTY_HEADER_ALIASES: dict[str, str] = {
    "sl": "original_serial_number",
    "s_no": "original_serial_number",
    "sno": "original_serial_number",
    "sl_no": "original_serial_number",
    "slno": "original_serial_number",
    "serial_no": "original_serial_number",
    "serial_number": "original_serial_number",
    "faculty_name": "name",
    "name_of_the_faculty": "name",
    "name_of_faculty": "name",
    "faculty": "name",
    "name": "name",
    "department": "department",
    "dept": "department",
    "designation": "designation",
    "subject_1": "subject_1",
    "subject1": "subject_1",
    "sub_1": "subject_1",
    "sub1": "subject_1",
    "subject_2": "subject_2",
    "subject2": "subject_2",
    "sub_2": "subject_2",
    "sub2": "subject_2",
    "subject_3": "subject_3",
    "subject3": "subject_3",
    "sub_3": "subject_3",
    "sub3": "subject_3",
    "year": "year",
    "semester": "semester",
    "sem": "semester",
    "section": "section",
    "sections": "section",
    "additional_administrative_responsibilities": "admin_responsibilities",
    "administrative_responsibilities": "admin_responsibilities",
    "additional_responsibilities": "admin_responsibilities",
    "responsibilities": "admin_responsibilities",
    "email": "email",
    "email_id": "email",
    "mobile": "mobile",
    "mobile_number": "mobile",
    "phone": "mobile",
    "status": "status",
}


def _norm_header(val: Any) -> str:
    txt = str(val or "").strip().lower()
    txt = re.sub(r"[^a-z0-9]+", "_", txt).strip("_")
    return txt


def _clean_cell_str(val: Any) -> str | None:
    if val is None:
        return None
    txt = " ".join(str(val).strip().split())
    if not txt or txt.lower() in ("nil", "none", "n/a", "na", "-", "--"):
        return None
    return txt


def _parse_serial_number(val: Any) -> int | None:
    if val is None:
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        num = int(val)
        return num if num > 0 else None
    raw = str(val).strip().rstrip(".")
    if raw.isdigit():
        num = int(raw)
        return num if num > 0 else None
    return None


@dataclass
class ParsedFacultyRow:
    original_serial_number: int
    name: str
    department: str
    designation: str | None
    subjects: list[tuple[int, str]]
    year: str | None
    semester: str | None
    section: str | None
    admin_responsibilities: str | None
    email: str | None
    mobile: str | None
    status: str


def detect_missing_serial_numbers(serial_numbers: list[int]) -> list[int]:
    """Identify gaps in original serial numbers without fabricating missing entries."""
    if not serial_numbers:
        return []
    present = set(serial_numbers)
    max_sn = max(present)
    return [sn for sn in range(1, max_sn + 1) if sn not in present]


def parse_faculty_excel(content: bytes) -> tuple[list[ParsedFacultyRow], list[str]]:
    wb = load_workbook(BytesIO(content), data_only=True)
    ws = wb.active

    # Locate the header row within top 15 rows
    header_row_idx: int | None = None
    col_map: dict[int, str] = {}

    for r_idx in range(1, min(ws.max_row, 15) + 1):
        row_vals = [ws.cell(row=r_idx, column=c).value for c in range(1, ws.max_column + 1)]
        candidate_map: dict[int, str] = {}
        for c_idx, raw_h in enumerate(row_vals, start=1):
            canonical = FACULTY_HEADER_ALIASES.get(_norm_header(raw_h))
            if canonical:
                candidate_map[c_idx] = canonical
        if "name" in candidate_map.values() and "original_serial_number" in candidate_map.values():
            header_row_idx = r_idx
            col_map = candidate_map
            break

    if header_row_idx is None:
        raise ValueError(
            "Unable to locate Faculty header columns (expected Serial Number / S.No and Faculty Name)."
        )

    # Carry forward unmerged values only where appropriate; never invent faculty names
    parsed: list[ParsedFacultyRow] = []
    seen_serials: set[int] = set()
    seen_names: set[str] = set()
    errors: list[str] = []

    for r_idx in range(header_row_idx + 1, ws.max_row + 1):
        row_dict: dict[str, Any] = {}
        for c_idx, field in col_map.items():
            row_dict[field] = ws.cell(row=r_idx, column=c_idx).value

        serial = _parse_serial_number(row_dict.get("original_serial_number"))
        raw_name = _clean_cell_str(row_dict.get("name"))

        # Skip blank spacing rows or empty serial placeholder rows without fabricating names
        if serial is None and raw_name is None:
            continue
        if serial is not None and raw_name is None:
            # Explicit blank serial row (e.g., missing faculty slot) -> leave pending verification
            continue
        if serial is None or raw_name is None:
            errors.append(f"Row {r_idx}: missing valid serial number or faculty name.")
            continue

        # Reject subject/header contamination rows
        if _norm_header(raw_name) in FACULTY_HEADER_ALIASES:
            continue

        name = normalize_name(raw_name)
        name_key = name.casefold()
        if serial in seen_serials or name_key in seen_names:
            errors.append(f"Row {r_idx}: duplicate faculty entry (S.No {serial}, {name}).")
            continue

        subjects: list[tuple[int, str]] = []
        for slot, key in ((1, "subject_1"), (2, "subject_2"), (3, "subject_3")):
            subj = _clean_cell_str(row_dict.get(key))
            if subj:
                subjects.append((slot, subj))

        email_raw = _clean_cell_str(row_dict.get("email"))
        email = None
        if email_raw:
            cand_email = normalize_email(email_raw)
            if is_valid_email(cand_email):
                email = cand_email

        mobile_raw = _clean_cell_str(row_dict.get("mobile"))
        mobile = None
        if mobile_raw:
            cand_mobile = normalize_mobile(mobile_raw)
            if MOBILE_REGEX.match(cand_mobile):
                mobile = cand_mobile

        status_raw = (_clean_cell_str(row_dict.get("status")) or "Active").title()
        status_val = status_raw if status_raw in ("Active", "Inactive") else "Active"

        seen_serials.add(serial)
        seen_names.add(name_key)
        parsed.append(
            ParsedFacultyRow(
                original_serial_number=serial,
                name=name,
                department=(_clean_cell_str(row_dict.get("department")) or "CSE"),
                designation=_clean_cell_str(row_dict.get("designation")),
                subjects=subjects,
                year=_clean_cell_str(row_dict.get("year")),
                semester=_clean_cell_str(row_dict.get("semester")),
                section=_clean_cell_str(row_dict.get("section")),
                admin_responsibilities=_clean_cell_str(row_dict.get("admin_responsibilities")),
                email=email,
                mobile=mobile,
                status=status_val,
            )
        )

    parsed.sort(key=lambda r: r.original_serial_number)
    return parsed, errors


def import_faculty_from_excel(
    db: Session, content: bytes, admin: Admin | None = None
) -> FacultyImportResponse:
    parsed_rows, parse_errors = parse_faculty_excel(content)
    existing_by_serial = {
        f.original_serial_number: f
        for f in db.execute(select(Faculty)).scalars().all()
    }
    existing_by_name = {
        f.name.casefold(): f for f in existing_by_serial.values()
    }

    imported_count = 0
    updated_count = 0
    skipped_count = 0

    for item in parsed_rows:
        subjects_summary = (
            " | ".join(f"{s}" for _, s in item.subjects) if item.subjects else None
        )
        faculty_code = f"FAC{item.original_serial_number:03d}"

        existing = existing_by_serial.get(item.original_serial_number) or existing_by_name.get(
            item.name.casefold()
        )
        if existing is None:
            fac = Faculty(
                faculty_code=faculty_code,
                original_serial_number=item.original_serial_number,
                name=item.name,
                department=item.department,
                designation=item.designation,
                subjects_assigned=subjects_summary,
                year=item.year,
                semester=item.semester,
                section=item.section,
                admin_responsibilities=item.admin_responsibilities,
                email=item.email,
                mobile=item.mobile,
                status=item.status,
            )
            db.add(fac)
            db.flush()
            for slot, subj_name in item.subjects:
                db.add(
                    FacultySubjectAllocation(
                        faculty_id=fac.id,
                        subject_order=slot,
                        subject_name=subj_name,
                        year=item.year,
                        semester=item.semester,
                        section=item.section,
                    )
                )
            imported_count += 1
        else:
            changed = (
                existing.name != item.name
                or existing.department != item.department
                or existing.designation != item.designation
                or existing.subjects_assigned != subjects_summary
                or existing.year != item.year
                or existing.semester != item.semester
                or existing.section != item.section
                or existing.admin_responsibilities != item.admin_responsibilities
                or (item.email is not None and existing.email != item.email)
                or (item.mobile is not None and existing.mobile != item.mobile)
            )
            if changed:
                existing.name = item.name
                existing.department = item.department
                existing.designation = item.designation
                existing.subjects_assigned = subjects_summary
                existing.year = item.year
                existing.semester = item.semester
                existing.section = item.section
                existing.admin_responsibilities = item.admin_responsibilities
                if item.email is not None:
                    existing.email = item.email
                if item.mobile is not None:
                    existing.mobile = item.mobile
                db.execute(
                    delete(FacultySubjectAllocation).where(
                        FacultySubjectAllocation.faculty_id == existing.id
                    )
                )
                for slot, subj_name in item.subjects:
                    db.add(
                        FacultySubjectAllocation(
                            faculty_id=existing.id,
                            subject_order=slot,
                            subject_name=subj_name,
                            year=item.year,
                            semester=item.semester,
                            section=item.section,
                        )
                    )
                updated_count += 1
            else:
                skipped_count += 1

    missing_serials = detect_missing_serial_numbers(
        [r.original_serial_number for r in parsed_rows]
    )

    if admin is not None:
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=None,
                action="IMPORT",
                details=(
                    f"Faculty Excel import: {imported_count} imported, {updated_count} updated, "
                    f"{skipped_count} unchanged. Pending serial gaps: {missing_serials}."
                ),
            )
        )

    db.commit()
    return FacultyImportResponse(
        total_rows_read=len(parsed_rows),
        imported_count=imported_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        missing_serial_numbers=missing_serials,
        errors=parse_errors,
    )
