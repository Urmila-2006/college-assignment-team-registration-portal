from __future__ import annotations

import colorsys
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
from io import BytesIO, StringIO
import json
import logging
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from openpyxl import Workbook, load_workbook
from openpyxl.styles.colors import COLOR_INDEX
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models import Student, StudentImportLog, TeamMember
from app.schemas import (
    StudentDataFileInfo,
    StudentDataManagementOverview,
    StudentImportChangePreview,
    StudentImportLogItem,
    StudentUploadResponse,
    StudentUploadRowError,
)
from app.security import hash_secret
from app.services.validation import (
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    MOBILE_REGEX,
    REG_NO_REGEX,
    SECTION_REGEX,
    VALID_GENDERS,
    VALID_SECTIONS,
    format_cgpa_display,
    format_dob_ddmmyyyy,
    is_valid_email,
    is_valid_student_name,
    normalize_branch,
    normalize_email,
    normalize_mobile,
    normalize_name,
    normalize_reg_no,
    normalize_year,
    parse_flexible_dob,
    resolve_student_group_code,
    validate_cgpa_value,
)

logger = logging.getLogger(__name__)
settings = get_settings()

MISSING_CGPA_TOKENS = {"", "-", "--", "na", "n/a", "not available", "nil", "null", "none"}
SUPPORTED_STUDENT_EXTENSIONS = (".xlsx", ".xlsm", ".csv")

HEADER_ALIASES: dict[str, str] = {
    "registration_number": "registration_number",
    "reg_no": "registration_number",
    "regno": "registration_number",
    "regd_no": "registration_number",
    "redg_no": "registration_number",
    "redgno": "registration_number",
    "roll_number": "registration_number",
    "roll_no": "registration_number",
    "htno": "registration_number",
    "hall_ticket_no": "registration_number",
    "student_id": "registration_number",
    "user_id": "registration_number",
    "name": "name",
    "student_name": "name",
    "full_name": "name",
    "date_of_birth": "date_of_birth",
    "dob": "date_of_birth",
    "birth_date": "date_of_birth",
    "gender": "gender",
    "mobile": "mobile_number",
    "mobile_number": "mobile_number",
    "phone": "mobile_number",
    "phone_number": "mobile_number",
    "email": "email",
    "email_id": "email",
    "cgpa": "cgpa",
    "gpa": "cgpa",
    "cumulative_gpa": "cgpa",
    "branch": "branch",
    "department": "branch",
    "dept": "branch",
    "programme": "branch",
    "year": "year",
    "academic_year": "year",
    "study_year": "year",
    "yr": "year",
    "section": "section",
    "group": "group_name",
    "group_name": "group_name",
}

DEFAULT_OFFICE_THEME_HEX = [
    "FFFFFF",  # 0: lt1
    "000000",  # 1: dk1
    "E7E6E6",  # 2: lt2
    "44546A",  # 3: dk2
    "4472C4",  # 4: accent1
    "ED7D31",  # 5: accent2
    "A5A5A5",  # 6: accent3
    "FFC000",  # 7: accent4 (Gold/Orange)
    "5B9BD5",  # 8: accent5
    "70AD47",  # 9: accent6 (Green)
]

THEME_ELEMENT_ORDER = (
    "lt1",
    "dk1",
    "lt2",
    "dk2",
    "accent1",
    "accent2",
    "accent3",
    "accent4",
    "accent5",
    "accent6",
)


@dataclass
class ParsedRowRecord:
    row_number: int
    data: dict[str, object]


def _canonical_header(raw: object) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", str(raw or "").strip().lower()).strip("_")
    return HEADER_ALIASES.get(key, key)


def _extract_theme_colors(wb) -> list[str]:
    loaded_theme = getattr(wb, "loaded_theme", None)
    if not loaded_theme:
        return list(DEFAULT_OFFICE_THEME_HEX)
    try:
        root = ET.fromstring(loaded_theme)
        ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        clr_scheme = root.find(".//a:clrScheme", ns)
        if clr_scheme is None:
            return list(DEFAULT_OFFICE_THEME_HEX)

        colors: list[str] = []
        for idx, tag_name in enumerate(THEME_ELEMENT_ORDER):
            el = clr_scheme.find(f"a:{tag_name}", ns)
            hex_val = DEFAULT_OFFICE_THEME_HEX[idx]
            if el is not None:
                srgb = el.find("a:srgbClr", ns)
                sys_clr = el.find("a:sysClr", ns)
                if srgb is not None and "val" in srgb.attrib:
                    hex_val = srgb.attrib["val"]
                elif sys_clr is not None and "lastClr" in sys_clr.attrib:
                    hex_val = sys_clr.attrib["lastClr"]
            colors.append(hex_val.upper())
        return colors
    except Exception:
        return list(DEFAULT_OFFICE_THEME_HEX)


def _apply_excel_tint(hex_rgb: str, tint: float | None) -> tuple[int, int, int]:
    r = int(hex_rgb[0:2], 16) / 255.0
    g = int(hex_rgb[2:4], 16) / 255.0
    b = int(hex_rgb[4:6], 16) / 255.0
    if not tint:
        return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))

    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if tint < 0:
        l = l * (1.0 + tint)
    else:
        l = l * (1.0 - tint) + tint
    l = max(0.0, min(1.0, l))
    nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
    return (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)))


def _resolve_cell_rgb(cell, theme_colors: list[str]) -> tuple[int, int, int] | None:
    fill = getattr(cell, "fill", None)
    if fill is None or fill.fill_type not in ("solid", "lightGrid"):
        return None
    color = fill.start_color
    if color is None:
        return None

    c_type = color.type
    if c_type == "rgb" and color.rgb:
        raw_rgb = str(color.rgb)
        if len(raw_rgb) == 8:
            raw_rgb = raw_rgb[2:]
        if len(raw_rgb) == 6 and raw_rgb != "000000":
            return (
                int(raw_rgb[0:2], 16),
                int(raw_rgb[2:4], 16),
                int(raw_rgb[4:6], 16),
            )
    elif c_type == "theme" and color.theme is not None:
        idx = int(color.theme)
        if 0 <= idx < len(theme_colors):
            return _apply_excel_tint(theme_colors[idx], color.tint)
    elif c_type == "indexed" and color.indexed is not None:
        idx = int(color.indexed)
        if 0 <= idx < len(COLOR_INDEX):
            raw_rgb = COLOR_INDEX[idx]
            if len(raw_rgb) == 8:
                raw_rgb = raw_rgb[2:]
            if len(raw_rgb) == 6:
                return (
                    int(raw_rgb[0:2], 16),
                    int(raw_rgb[2:4], 16),
                    int(raw_rgb[4:6], 16),
                )
    return None


def _classify_rgb_to_group(rgb: tuple[int, int, int]) -> str | None:
    r, g, b = rgb
    # Green fill (e.g. #A9D18E -> (169, 209, 142)) -> Group A
    if g > r + 10 and g > b + 10:
        return "A"
    # Orange / Gold / Amber fill (e.g. #FFE699 -> (255, 230, 153)) -> Group B
    if r > b + 20 and g > b + 10 and r >= g:
        return "B"
    return None


def _detect_row_group_from_cells(
    cells: list, theme_colors: list[str]
) -> str | None:
    for cell in cells:
        rgb = _resolve_cell_rgb(cell, theme_colors)
        if rgb is None:
            continue
        group_code = _classify_rgb_to_group(rgb)
        if group_code is not None:
            return group_code
    return None


def _extract_rows_from_csv(file_bytes: bytes) -> list[ParsedRowRecord]:
    text = file_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")
    canonical_map = {col: _canonical_header(col) for col in reader.fieldnames}
    rows: list[ParsedRowRecord] = []
    for row_num, raw_row in enumerate(reader, start=2):
        normalized_row: dict[str, object] = {}
        for orig_col, val in raw_row.items():
            if orig_col is None:
                continue
            normalized_row[canonical_map[orig_col]] = val
        if any(str(v or "").strip() for v in normalized_row.values()):
            rows.append(ParsedRowRecord(row_number=row_num, data=normalized_row))
    return rows


def _find_header_in_sheet(ws) -> tuple[int | None, list[str]]:
    max_scan = min(ws.max_row, 15)
    for r_idx in range(1, max_scan + 1):
        row_cells = [ws.cell(r_idx, c) for c in range(1, ws.max_column + 1)]
        candidate_headers = [_canonical_header(cell.value) for cell in row_cells]
        header_set = set(candidate_headers)
        if {"registration_number", "name", "date_of_birth"}.issubset(header_set):
            return r_idx, candidate_headers
    return None, []


def _extract_rows_from_xlsx(file_bytes: bytes) -> list[ParsedRowRecord]:
    wb = load_workbook(filename=BytesIO(file_bytes), data_only=True)
    # Prefer the official "All Students" worksheet when present, otherwise locate first valid roster sheet
    candidate_names: list[str] = []
    for preferred in ("All Students", "Sheet1"):
        for name in wb.sheetnames:
            if name.strip().lower() == preferred.lower() and name not in candidate_names:
                candidate_names.append(name)
    for name in wb.sheetnames:
        if name not in candidate_names:
            candidate_names.append(name)

    ws = None
    header_row_idx: int | None = None
    canonical_headers: list[str] = []
    for sheet_name in candidate_names:
        candidate_ws = wb[sheet_name]
        found_row, found_headers = _find_header_in_sheet(candidate_ws)
        if found_row is not None:
            ws = candidate_ws
            header_row_idx = found_row
            canonical_headers = found_headers
            break

    if ws is None or header_row_idx is None:
        raise ValueError(
            "Could not locate header row with registration_number/Reg.No/HTNO, Name, and DoB columns."
        )

    theme_colors = _extract_theme_colors(wb)

    active_col_indices = [
        idx + 1 for idx, h in enumerate(canonical_headers) if h
    ]

    rows: list[ParsedRowRecord] = []
    for r_idx in range(header_row_idx + 1, ws.max_row + 1):
        row_cells = [ws.cell(r_idx, col_num) for col_num in active_col_indices]
        row_dict: dict[str, object] = {}
        for col_num, cell in zip(active_col_indices, row_cells):
            header_name = canonical_headers[col_num - 1]
            if header_name:
                row_dict[header_name] = cell.value

        if not any(str(v or "").strip() for v in row_dict.values()):
            continue

        if not str(row_dict.get("group_name") or "").strip():
            detected_group = _detect_row_group_from_cells(row_cells, theme_colors)
            if detected_group is not None:
                row_dict["group_name"] = detected_group

        rows.append(ParsedRowRecord(row_number=r_idx, data=row_dict))

    return rows


def _normalize_group_value(raw_group: object) -> str | None:
    if raw_group is None:
        return None
    val = str(raw_group).strip().upper()
    if not val:
        return None
    if val in ("A", "GROUP A", "GROUP_A"):
        return "A"
    if val in ("B", "GROUP B", "GROUP_B"):
        return "B"
    raise ValueError(f"Invalid group '{raw_group}'. Expected Group A ('A') or Group B ('B').")


def _parse_optional_cgpa(raw_cgpa: object) -> tuple[Decimal | None, bool]:
    """Return (validated_cgpa, was_missing). Raises ValueError on malformed/out-of-range values."""
    if raw_cgpa is None:
        return None, True
    if isinstance(raw_cgpa, (int, float, Decimal)):
        return validate_cgpa_value(raw_cgpa), False
    cleaned = str(raw_cgpa).strip()
    if cleaned.lower() in MISSING_CGPA_TOKENS:
        return None, True
    return validate_cgpa_value(cleaned), False


def _canonical_decimal(val: Decimal | float | int | None) -> Decimal | None:
    if val is None:
        return None
    return validate_cgpa_value(val)


def _compute_file_hash(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def _is_student_data_file(path: Path) -> bool:
    name = path.name
    if not path.is_file():
        return False
    if name.startswith("~$") or name.startswith("."):
        return False
    return path.suffix.lower() in SUPPORTED_STUDENT_EXTENSIONS


def _looks_like_student_workbook(path: Path) -> bool:
    try:
        raw = path.read_bytes()
        if path.suffix.lower() == ".csv":
            return len(_extract_rows_from_csv(raw)) >= 0
        wb = load_workbook(filename=BytesIO(raw), data_only=True, read_only=True)
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for r_idx, row in enumerate(ws.iter_rows(max_row=15, values_only=True), start=1):
                if not row:
                    continue
                header_set = {_canonical_header(v) for v in row}
                if {"registration_number", "name", "date_of_birth"}.issubset(header_set):
                    return True
        return False
    except Exception:
        return False


def discover_latest_student_data_file(data_dir: Path | None = None) -> Path | None:
    """Locate the newest student Excel/CSV file inside backend/data/ regardless of filename."""
    target_dir = data_dir or settings.student_data_dir_path
    if not target_dir.exists() or not target_dir.is_dir():
        return None

    candidates = [p for p in target_dir.iterdir() if _is_student_data_file(p)]
    if not candidates:
        return None

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for candidate in candidates:
        if _looks_like_student_workbook(candidate):
            return candidate
    return candidates[0]


def _serialize_import_log(log: StudentImportLog) -> StudentImportLogItem:
    return StudentImportLogItem(
        id=log.id,
        admin_username=log.admin_username,
        filename=log.filename,
        file_hash=log.file_hash,
        source_type=log.source_type,
        status=log.status,
        total_rows=log.total_rows,
        inserted_count=log.inserted_count,
        updated_count=log.updated_count,
        unchanged_count=log.unchanged_count,
        invalid_count=log.invalid_count,
        duplicate_count=log.duplicate_count,
        manual_verification_count=log.manual_verification_count,
        created_at=log.created_at,
    )


def record_student_import_log(
    db: Session,
    *,
    filename: str,
    file_hash: str | None,
    source_type: str,
    admin_id: int | None = None,
    admin_username: str = "system",
    summary: StudentUploadResponse | None = None,
    error_message: str | None = None,
) -> StudentImportLog:
    if error_message is not None or summary is None:
        status_val = "FAILED"
        details_payload = {"error": error_message or "Import failed."}
        log = StudentImportLog(
            admin_id=admin_id,
            admin_username=admin_username,
            filename=filename,
            file_hash=file_hash,
            source_type=source_type,
            status=status_val,
            details=json.dumps(details_payload),
        )
    else:
        status_val = (
            "PARTIAL"
            if (summary.invalid_count > 0 or summary.manual_verification_count > 0)
            else "SUCCESS"
        )
        details_payload = {
            "errors": [e.model_dump() for e in summary.errors[:50]],
            "manual_verification_rows": [
                m.model_dump() for m in summary.manual_verification_rows[:50]
            ],
            "removed_count": summary.removed_count,
        }
        log = StudentImportLog(
            admin_id=admin_id,
            admin_username=admin_username,
            filename=filename,
            file_hash=file_hash,
            source_type=source_type,
            status=status_val,
            total_rows=summary.total_rows,
            inserted_count=summary.imported_count,
            updated_count=summary.updated_count,
            unchanged_count=summary.unchanged_count,
            invalid_count=summary.invalid_count,
            duplicate_count=summary.duplicate_count,
            manual_verification_count=summary.manual_verification_count,
            details=json.dumps(details_payload),
        )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def import_students_from_file(
    db: Session,
    filename: str,
    file_bytes: bytes,
    *,
    dry_run: bool = False,
    replace_missing: bool = False,
) -> StudentUploadResponse:
    lower_name = filename.lower()
    if lower_name.endswith(".csv"):
        parsed_rows = _extract_rows_from_csv(file_bytes)
    elif lower_name.endswith((".xlsx", ".xlsm")):
        parsed_rows = _extract_rows_from_xlsx(file_bytes)
    else:
        raise ValueError("Unsupported file type. Please upload a .csv or .xlsx file.")

    if not parsed_rows:
        raise ValueError("The uploaded file contains no student records.")

    required_cols = {"registration_number", "name", "date_of_birth"}
    present_cols = set(parsed_rows[0].data.keys())
    missing_cols = required_cols - present_cols
    if missing_cols:
        raise ValueError(
            "Missing required column(s): "
            + ", ".join(sorted(missing_cols))
            + ". Required: registration_number (or HTNO/Reg.No), name, date_of_birth."
        )

    existing_students: dict[str, Student] = {
        s.registration_number: s for s in db.query(Student).all()
    }
    registered_student_ids: set[int] = {
        sid
        for (sid,) in db.query(TeamMember.student_id).all()
    }
    email_owners: dict[str, str] = {}
    mobile_owners: dict[str, str] = {}
    for s in existing_students.values():
        if s.email:
            email_owners[normalize_email(s.email)] = s.registration_number
        if s.mobile_number:
            mobile_owners[normalize_mobile(s.mobile_number)] = s.registration_number
    for tm in db.query(TeamMember).all():
        if tm.email:
            email_owners[normalize_email(tm.email)] = tm.registration_number
        if tm.mobile_number:
            mobile_owners[normalize_mobile(tm.mobile_number)] = tm.registration_number

    seen_in_file: set[str] = set()

    imported_count = 0
    updated_count = 0
    unchanged_count = 0
    skipped_count = 0
    duplicate_count = 0
    invalid_count = 0
    removed_count = 0
    group_a_count = 0
    group_b_count = 0
    errors: list[StudentUploadRowError] = []
    manual_verification_rows: list[StudentUploadRowError] = []
    preview_changes: list[StudentImportChangePreview] = []
    upsert_rows: list[dict[str, object]] = []
    new_insert_rows: list[dict[str, object]] = []
    delete_ids: list[int] = []

    for record in parsed_rows:
        row_idx = record.row_number
        row = record.data
        raw_reg = str(row.get("registration_number") or "").strip()
        raw_name = str(row.get("name") or "").strip()
        raw_dob = row.get("date_of_birth")

        try:
            reg_no = normalize_reg_no(raw_reg)
            if not REG_NO_REGEX.match(reg_no):
                raise ValueError("Invalid registration number format (expected e.g., 24091A0501).")

            if reg_no in seen_in_file:
                duplicate_count += 1
                skipped_count += 1
                manual_verification_rows.append(
                    StudentUploadRowError(
                        row_number=row_idx,
                        registration_number=reg_no,
                        error="Duplicate registration number in file; skipped to preserve the first row.",
                    )
                )
                continue

            name = normalize_name(raw_name)
            if not is_valid_student_name(name):
                raise ValueError("Student name must contain 2-100 valid alphabetic characters.")
            if raw_dob is None or str(raw_dob).strip() == "":
                raise ValueError("Date of birth is required.")
            dob = parse_flexible_dob(raw_dob)
            dob_str = format_dob_ddmmyyyy(dob)

            gender_raw = str(row.get("gender") or "").strip().title()
            gender = gender_raw if gender_raw else None
            if gender is not None and gender not in VALID_GENDERS:
                raise ValueError("Gender must be Male or Female.")

            section_raw = str(row.get("section") or "").strip().upper()
            section = section_raw if section_raw else None
            if section is not None and not SECTION_REGEX.match(section):
                raise ValueError("Section must be A1-A6.")

            branch = normalize_branch(row.get("branch"))
            year = normalize_year(row.get("year"))

            explicit_group = _normalize_group_value(row.get("group_name"))
            group_code = resolve_student_group_code(explicit_group, section)
            if explicit_group and section:
                sec_group = resolve_student_group_code(None, section)
                if sec_group != explicit_group:
                    raise ValueError(
                        f"Section {section} belongs to Group {sec_group}, conflicting with Group {explicit_group}."
                    )

            mobile_raw = str(row.get("mobile_number") or "").strip()
            mobile_number = None
            if mobile_raw:
                cleaned_mobile = normalize_mobile(mobile_raw)
                if not MOBILE_REGEX.match(cleaned_mobile):
                    raise ValueError("Mobile number must be a valid 10-digit Indian number.")
                owner_reg = mobile_owners.get(cleaned_mobile)
                if owner_reg and owner_reg != reg_no:
                    raise ValueError(DUPLICATE_MOBILE_MESSAGE)
                mobile_number = cleaned_mobile

            email_raw = normalize_email(row.get("email")) or None
            if email_raw and not is_valid_email(email_raw):
                raise ValueError("Invalid email address.")
            if email_raw:
                owner_reg = email_owners.get(email_raw)
                if owner_reg and owner_reg != reg_no:
                    raise ValueError(DUPLICATE_EMAIL_MESSAGE)

            cgpa, cgpa_missing = _parse_optional_cgpa(row.get("cgpa"))

            seen_in_file.add(reg_no)
            if email_raw:
                email_owners[email_raw] = reg_no
            if mobile_number:
                mobile_owners[mobile_number] = reg_no

            if group_code == "A":
                group_a_count += 1
            elif group_code == "B":
                group_b_count += 1

            existing = existing_students.get(reg_no)
            if existing is not None:
                existing_cgpa_dec = _canonical_decimal(existing.cgpa)
                if cgpa is None and "cgpa" in row and existing_cgpa_dec is not None:
                    manual_verification_rows.append(
                        StudentUploadRowError(
                            row_number=row_idx,
                            registration_number=reg_no,
                            error=(
                                "CGPA is blank/unavailable in Excel; preserved existing valid CGPA "
                                f"({format_cgpa_display(existing_cgpa_dec)})."
                            ),
                        )
                    )
                elif cgpa is None and "cgpa" in row and existing_cgpa_dec is None:
                    manual_verification_rows.append(
                        StudentUploadRowError(
                            row_number=row_idx,
                            registration_number=reg_no,
                            error="CGPA unavailable in Excel (displayed as Not Available).",
                        )
                    )

                next_branch = branch if branch is not None else (existing.branch or "CSE")
                next_year = year if year is not None else (existing.year or "III Year")
                next_cgpa = cgpa if cgpa is not None else existing_cgpa_dec

                changed_fields: list[str] = []
                if existing.name != name:
                    changed_fields.append("name")
                if existing.date_of_birth != dob:
                    changed_fields.append("date_of_birth")
                if gender is not None and existing.gender != gender:
                    changed_fields.append("gender")
                if group_code is not None and existing.group_name != group_code:
                    changed_fields.append("group_name")
                if section is not None and existing.section != section:
                    changed_fields.append("section")
                if existing.branch != next_branch:
                    changed_fields.append("branch")
                if existing.year != next_year:
                    changed_fields.append("year")
                if mobile_number is not None and existing.mobile_number != mobile_number:
                    changed_fields.append("mobile_number")
                if email_raw is not None and existing.email != email_raw:
                    changed_fields.append("email")
                if cgpa is not None and existing_cgpa_dec != cgpa:
                    changed_fields.append("cgpa")

                if not changed_fields:
                    unchanged_count += 1
                    skipped_count += 1
                    continue

                next_pwd_hash = (
                    hash_secret(dob_str)
                    if (existing.date_of_birth != dob and not existing.is_password_set)
                    else existing.password_hash
                )
                next_section = section if section is not None else existing.section
                upsert_rows.append(
                    {
                        "registration_number": reg_no,
                        "name": name,
                        "date_of_birth": dob,
                        "password_hash": next_pwd_hash,
                        "is_password_set": existing.is_password_set,
                        "gender": gender if gender is not None else existing.gender,
                        "mobile_number": mobile_number if mobile_number is not None else existing.mobile_number,
                        "email": email_raw if email_raw is not None else existing.email,
                        "cgpa": next_cgpa,
                        "branch": next_branch,
                        "year": next_year,
                        "section": next_section,
                        "group_name": group_code if group_code is not None else existing.group_name,
                    }
                )
                preview_changes.append(
                    StudentImportChangePreview(
                        registration_number=reg_no,
                        name=name,
                        action="UPDATE",
                        section=next_section,
                        branch=next_branch,
                        year=next_year,
                        previous_cgpa=float(existing_cgpa_dec) if existing_cgpa_dec is not None else None,
                        new_cgpa=float(next_cgpa) if next_cgpa is not None else None,
                        previous_cgpa_display=format_cgpa_display(existing_cgpa_dec),
                        new_cgpa_display=format_cgpa_display(next_cgpa),
                        changed_fields=changed_fields,
                    )
                )
                updated_count += 1
            else:
                if cgpa_missing and "cgpa" in row:
                    manual_verification_rows.append(
                        StudentUploadRowError(
                            row_number=row_idx,
                            registration_number=reg_no,
                            error="CGPA unavailable in Excel (stored as Not Available).",
                        )
                    )
                resolved_branch = branch or "CSE"
                resolved_year = year or "III Year"
                new_insert_rows.append(
                    {
                        "registration_number": reg_no,
                        "name": name,
                        "date_of_birth": dob,
                        "password_hash": hash_secret(dob_str),
                        "is_password_set": False,
                        "gender": gender,
                        "mobile_number": mobile_number,
                        "email": email_raw,
                        "cgpa": cgpa,
                        "branch": resolved_branch,
                        "year": resolved_year,
                        "section": section,
                        "group_name": group_code,
                    }
                )
                preview_changes.append(
                    StudentImportChangePreview(
                        registration_number=reg_no,
                        name=name,
                        action="INSERT",
                        section=section,
                        branch=resolved_branch,
                        year=resolved_year,
                        previous_cgpa=None,
                        new_cgpa=float(cgpa) if cgpa is not None else None,
                        previous_cgpa_display="Not Available",
                        new_cgpa_display=format_cgpa_display(cgpa),
                        changed_fields=["new_record"],
                    )
                )
                imported_count += 1
        except Exception as exc:
            invalid_count += 1
            errors.append(
                StudentUploadRowError(
                    row_number=row_idx,
                    registration_number=raw_reg or None,
                    error=str(exc),
                )
            )

    if replace_missing:
        for reg_no, existing in existing_students.items():
            if reg_no in seen_in_file:
                continue
            if existing.id in registered_student_ids:
                manual_verification_rows.append(
                    StudentUploadRowError(
                        row_number=0,
                        registration_number=reg_no,
                        error="Absent from Excel during full replacement, but preserved because student is registered in a team.",
                    )
                )
                continue
            delete_ids.append(existing.id)
            preview_changes.append(
                StudentImportChangePreview(
                    registration_number=reg_no,
                    name=existing.name,
                    action="DELETE",
                    section=existing.section,
                    branch=existing.branch,
                    year=existing.year,
                    previous_cgpa=float(existing.cgpa) if existing.cgpa is not None else None,
                    new_cgpa=None,
                    previous_cgpa_display=format_cgpa_display(existing.cgpa),
                    new_cgpa_display="Removed",
                    changed_fields=["removed_missing"],
                )
            )
            removed_count += 1

    if new_insert_rows:
        upsert_rows.extend(new_insert_rows)

    if not dry_run and (upsert_rows or delete_ids):
        try:
            if upsert_rows:
                dialect_name = db.bind.dialect.name if db.bind is not None else ""
                if dialect_name == "postgresql":
                    chunk_size = 250
                    for start in range(0, len(upsert_rows), chunk_size):
                        batch = upsert_rows[start : start + chunk_size]
                        stmt = pg_insert(Student).values(batch)
                        stmt = stmt.on_conflict_do_update(
                            index_elements=[Student.registration_number],
                            set_={
                                "name": stmt.excluded.name,
                                "date_of_birth": stmt.excluded.date_of_birth,
                                "password_hash": stmt.excluded.password_hash,
                                "gender": stmt.excluded.gender,
                                "mobile_number": stmt.excluded.mobile_number,
                                "email": stmt.excluded.email,
                                "cgpa": stmt.excluded.cgpa,
                                "branch": stmt.excluded.branch,
                                "year": stmt.excluded.year,
                                "section": stmt.excluded.section,
                                "group_name": stmt.excluded.group_name,
                                "updated_at": func.now(),
                            },
                        )
                        db.execute(stmt)
                else:
                    for item in upsert_rows:
                        existing = existing_students.get(str(item["registration_number"]))
                        if existing is not None:
                            for key, val in item.items():
                                setattr(existing, key, val)
                        else:
                            db.add(Student(**item))
            if delete_ids:
                db.query(Student).filter(Student.id.in_(delete_ids)).delete(
                    synchronize_session=False
                )
            db.commit()
        except Exception:
            db.rollback()
            raise

    return StudentUploadResponse(
        filename=Path(filename).name,
        dry_run=dry_run,
        total_rows=len(parsed_rows),
        imported_count=imported_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        unchanged_count=unchanged_count,
        duplicate_count=duplicate_count,
        invalid_count=invalid_count,
        failed_count=len(errors),
        manual_verification_count=len(manual_verification_rows),
        removed_count=removed_count,
        group_a_count=group_a_count,
        group_b_count=group_b_count,
        errors=errors,
        manual_verification_rows=manual_verification_rows,
        preview_changes=preview_changes,
    )


def get_student_data_management_overview(
    db: Session,
    data_dir: Path | None = None,
) -> StudentDataManagementOverview:
    target_dir = data_dir or settings.student_data_dir_path
    total_students = db.query(func.count(Student.id)).scalar() or 0
    with_cgpa = (
        db.query(func.count(Student.id))
        .filter(Student.cgpa.isnot(None))
        .scalar()
        or 0
    )
    without_cgpa = max(0, int(total_students) - int(with_cgpa))

    recent_logs = (
        db.query(StudentImportLog)
        .order_by(StudentImportLog.created_at.desc(), StudentImportLog.id.desc())
        .limit(10)
        .all()
    )
    last_log = recent_logs[0] if recent_logs else None
    last_success_log = next(
        (log for log in recent_logs if log.status in ("SUCCESS", "PARTIAL")),
        last_log,
    )

    latest_file = discover_latest_student_data_file(target_dir)
    if latest_file is None:
        file_info = StudentDataFileInfo(found=False)
    else:
        stat = latest_file.stat()
        raw_bytes = latest_file.read_bytes()
        file_hash = _compute_file_hash(raw_bytes)
        is_new_or_modified = (
            last_success_log is None or last_success_log.file_hash != file_hash
        )
        file_info = StudentDataFileInfo(
            found=True,
            filename=latest_file.name,
            relative_path=f"backend/data/{latest_file.name}",
            size_bytes=stat.st_size,
            modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            file_hash=file_hash,
            is_new_or_modified=is_new_or_modified,
        )

    return StudentDataManagementOverview(
        data_directory="backend/data/",
        total_students_in_db=int(total_students),
        students_with_cgpa=int(with_cgpa),
        students_without_cgpa=int(without_cgpa),
        latest_data_file=file_info,
        last_import=_serialize_import_log(last_log) if last_log else None,
        recent_logs=[_serialize_import_log(log) for log in recent_logs],
    )


def import_latest_from_data_dir(
    db: Session,
    *,
    dry_run: bool = False,
    replace_missing: bool = False,
    admin_id: int | None = None,
    admin_username: str = "system",
    source_type: str = "DATA_DIR",
    data_dir: Path | None = None,
) -> StudentUploadResponse:
    latest_file = discover_latest_student_data_file(data_dir)
    if latest_file is None:
        raise ValueError(
            "No supported Excel (.xlsx/.xlsm) or CSV file found inside backend/data/."
        )

    raw_bytes = latest_file.read_bytes()
    file_hash = _compute_file_hash(raw_bytes)
    try:
        summary = import_students_from_file(
            db,
            latest_file.name,
            raw_bytes,
            dry_run=dry_run,
            replace_missing=replace_missing,
        )
    except Exception as exc:
        if not dry_run:
            try:
                record_student_import_log(
                    db,
                    filename=latest_file.name,
                    file_hash=file_hash,
                    source_type=source_type,
                    admin_id=admin_id,
                    admin_username=admin_username,
                    error_message=str(exc),
                )
            except Exception:
                logger.exception("Failed recording failed student import log.")
        raise

    if not dry_run:
        record_student_import_log(
            db,
            filename=latest_file.name,
            file_hash=file_hash,
            source_type=source_type,
            admin_id=admin_id,
            admin_username=admin_username,
            summary=summary,
        )
        logger.info(
            "Student Excel import (%s) by %s completed for %s: inserted=%d, updated=%d, unchanged=%d, invalid=%d, duplicate=%d, manual_verify=%d",
            source_type,
            admin_username,
            latest_file.name,
            summary.imported_count,
            summary.updated_count,
            summary.unchanged_count,
            summary.invalid_count,
            summary.duplicate_count,
            summary.manual_verification_count,
        )
    return summary


def generate_sample_template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Students_Template"
    headers = [
        "registration_number",
        "name",
        "date_of_birth",
        "gender",
        "branch",
        "year",
        "section",
        "mobile_number",
        "email",
        "cgpa",
    ]
    ws.append(headers)
    ws.append(
        [
            "24091A0501",
            "Aarav Sharma",
            "15-08-2006",
            "Male",
            "CSE",
            "III Year",
            "A1",
            "9876543210",
            "aarav.sharma@college.edu",
            8.7542,
        ]
    )
    ws.append(
        [
            "24091A0502",
            "Diya Reddy",
            "22-03-2006",
            "Female",
            "CSE",
            "III Year",
            "A4",
            "9876543211",
            "diya.reddy@college.edu",
            9.1050,
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    with SessionLocal() as session:
        if len(sys.argv) >= 2:
            target_path = Path(sys.argv[1])
            raw_bytes = target_path.read_bytes()
            file_hash = _compute_file_hash(raw_bytes)
            summary = import_students_from_file(session, target_path.name, raw_bytes)
            record_student_import_log(
                session,
                filename=target_path.name,
                file_hash=file_hash,
                source_type="CLI",
                admin_username="cli",
                summary=summary,
            )
        else:
            summary = import_latest_from_data_dir(
                session, source_type="CLI", admin_username="cli"
            )
        print(summary.model_dump_json(indent=2))
