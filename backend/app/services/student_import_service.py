from __future__ import annotations

import colorsys
import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
import re
import sys
import xml.etree.ElementTree as ET

from openpyxl import Workbook, load_workbook
from openpyxl.styles.colors import COLOR_INDEX
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Student, TeamMember
from app.schemas import StudentUploadResponse, StudentUploadRowError
from app.security import hash_secret
from app.services.validation import (
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    MOBILE_REGEX,
    REG_NO_REGEX,
    VALID_GENDERS,
    VALID_SECTIONS,
    format_dob_ddmmyyyy,
    normalize_email,
    normalize_mobile,
    normalize_name,
    normalize_reg_no,
    parse_flexible_dob,
    resolve_student_group_code,
    validate_cgpa_value,
)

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


BATCH_NUMBER_PREFIX = "24CSE"


def allocate_batch_numbers(db: Session, count: int) -> list[str]:
    """Allocate `count` unique sequential 24CSE### batch numbers above current max."""
    if count <= 0:
        return []
    existing_values = [
        row[0]
        for row in db.query(Student.batch_number)
        .filter(Student.batch_number.isnot(None))
        .all()
    ]
    used_nums: set[int] = set()
    for val in existing_values:
        s = str(val or "").strip().upper()
        if s.startswith(BATCH_NUMBER_PREFIX):
            suffix = s[len(BATCH_NUMBER_PREFIX) :]
            if suffix.isdigit():
                used_nums.add(int(suffix))
    next_seq = (max(used_nums) + 1) if used_nums else 1
    allocated: list[str] = []
    while len(allocated) < count:
        while next_seq in used_nums:
            next_seq += 1
        allocated.append(f"{BATCH_NUMBER_PREFIX}{next_seq:03d}")
        used_nums.add(next_seq)
        next_seq += 1
    return allocated


def generate_next_batch_number(db: Session) -> str:
    return allocate_batch_numbers(db, 1)[0]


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


def _extract_rows_from_xlsx(file_bytes: bytes) -> list[ParsedRowRecord]:
    wb = load_workbook(filename=BytesIO(file_bytes), data_only=True)
    # Prefer the official "All Students" worksheet when present
    if "All Students" in wb.sheetnames:
        ws = wb["All Students"]
    else:
        matched_sheet = next(
            (name for name in wb.sheetnames if name.strip().lower() == "all students"),
            None,
        )
        ws = wb[matched_sheet] if matched_sheet else wb.active
    theme_colors = _extract_theme_colors(wb)

    header_row_idx: int | None = None
    canonical_headers: list[str] = []
    max_scan = min(ws.max_row, 15)

    for r_idx in range(1, max_scan + 1):
        row_cells = [ws.cell(r_idx, c) for c in range(1, ws.max_column + 1)]
        candidate_headers = [_canonical_header(cell.value) for cell in row_cells]
        header_set = set(candidate_headers)
        if {"registration_number", "name", "date_of_birth"}.issubset(header_set):
            header_row_idx = r_idx
            canonical_headers = candidate_headers
            break

    if header_row_idx is None:
        raise ValueError(
            "Could not locate header row with registration_number/HTNO, Name, and DoB columns."
        )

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


def import_students_from_file(
    db: Session,
    filename: str,
    file_bytes: bytes,
    *,
    dry_run: bool = False,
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
            + ". Required: registration_number (or HTNO/Redg NO), name, date_of_birth."
        )

    existing_students: dict[str, Student] = {
        s.registration_number: s for s in db.query(Student).all()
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
    skipped_count = 0
    duplicate_count = 0
    invalid_count = 0
    group_a_count = 0
    group_b_count = 0
    errors: list[StudentUploadRowError] = []
    upsert_rows: list[dict[str, object]] = []
    new_insert_rows: list[dict[str, object]] = []

    for record in parsed_rows:
        row_idx = record.row_number
        row = record.data
        raw_reg = str(row.get("registration_number") or "").strip()
        raw_name = str(row.get("name") or "").strip()
        raw_dob = row.get("date_of_birth")

        try:
            reg_no = normalize_reg_no(raw_reg)
            if not REG_NO_REGEX.match(reg_no):
                raise ValueError("Invalid registration number format.")

            if reg_no in seen_in_file:
                duplicate_count += 1
                skipped_count += 1
                continue

            name = normalize_name(raw_name)
            if len(name) < 2:
                raise ValueError("Student name must be at least 2 characters.")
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
            if section is not None and section not in VALID_SECTIONS:
                raise ValueError("Section must be A1-A6.")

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
            if email_raw and "@" not in email_raw:
                raise ValueError("Invalid email address.")
            if email_raw:
                owner_reg = email_owners.get(email_raw)
                if owner_reg and owner_reg != reg_no:
                    raise ValueError(DUPLICATE_EMAIL_MESSAGE)

            cgpa_raw = row.get("cgpa")
            cgpa = None
            if cgpa_raw is not None and str(cgpa_raw).strip() != "":
                cgpa = validate_cgpa_value(cgpa_raw)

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
                changed = (
                    existing.name != name
                    or existing.date_of_birth != dob
                    or (gender is not None and existing.gender != gender)
                    or (group_code is not None and existing.group_name != group_code)
                    or (section is not None and existing.section != section)
                    or (mobile_number is not None and existing.mobile_number != mobile_number)
                    or (email_raw is not None and existing.email != email_raw)
                    or (cgpa is not None and existing.cgpa != cgpa)
                )
                if not changed:
                    skipped_count += 1
                    continue

                next_pwd_hash = (
                    hash_secret(dob_str)
                    if (existing.date_of_birth != dob and not existing.is_password_set)
                    else existing.password_hash
                )
                upsert_rows.append(
                    {
                        "batch_number": existing.batch_number,
                        "registration_number": reg_no,
                        "name": name,
                        "date_of_birth": dob,
                        "password_hash": next_pwd_hash,
                        "is_password_set": existing.is_password_set,
                        "gender": gender if gender is not None else existing.gender,
                        "mobile_number": mobile_number if mobile_number is not None else existing.mobile_number,
                        "email": email_raw if email_raw is not None else existing.email,
                        "cgpa": cgpa if cgpa is not None else existing.cgpa,
                        "section": section if section is not None else existing.section,
                        "group_name": group_code if group_code is not None else existing.group_name,
                    }
                )
                updated_count += 1
            else:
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
                        "section": section,
                        "group_name": group_code,
                    }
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

    if new_insert_rows:
        allocated = allocate_batch_numbers(db, len(new_insert_rows))
        for item, bn in zip(new_insert_rows, allocated):
            item["batch_number"] = bn
        upsert_rows.extend(new_insert_rows)

    if not dry_run and upsert_rows:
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
        db.commit()

    return StudentUploadResponse(
        total_rows=len(parsed_rows),
        imported_count=imported_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        duplicate_count=duplicate_count,
        invalid_count=invalid_count,
        failed_count=len(errors),
        group_a_count=group_a_count,
        group_b_count=group_b_count,
        errors=errors,
    )


def generate_sample_template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Students_Template"
    headers = [
        "registration_number",
        "name",
        "date_of_birth",
        "gender",
        "group_name",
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
            "A",
            "",
            "9876543210",
            "aarav.sharma@college.edu",
            8.75,
        ]
    )
    ws.append(
        [
            "24091A0502",
            "Diya Reddy",
            "22-03-2006",
            "Female",
            "B",
            "",
            "9876543211",
            "diya.reddy@college.edu",
            9.10,
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m app.services.student_import_service <excel_path>")
        sys.exit(1)
    target_path = sys.argv[1]
    with open(target_path, "rb") as fh:
        raw_bytes = fh.read()
    with SessionLocal() as session:
        summary = import_students_from_file(session, target_path, raw_bytes)
        print(summary.model_dump_json(indent=2))
