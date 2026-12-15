"""Shared validation constants and helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal

SECTION_TO_GROUP: dict[str, str] = {
    "A1": "Group A",
    "A2": "Group A",
    "A3": "Group A",
    "A4": "Group B",
    "A5": "Group B",
    "A6": "Group B",
}

GROUP_PREFIXES: dict[str, str] = {
    "Group A": "GA",
    "Group B": "GB",
}

GROUP_CODE_TO_DISPLAY: dict[str, str] = {
    "A": "Group A",
    "B": "Group B",
}

GROUP_DISPLAY_TO_CODE: dict[str, str] = {
    "Group A": "A",
    "Group B": "B",
}

VALID_GENDERS = ("Male", "Female")
VALID_SECTIONS = ("A1", "A2", "A3", "A4", "A5", "A6")

DOB_REGEX = re.compile(r"^(0[1-9]|[12][0-9]|3[01])-(0[1-9]|1[0-2])-(\d{4})$")
REG_NO_REGEX = re.compile(r"^[A-Z0-9]{4,32}$")
MOBILE_REGEX = re.compile(r"^\d{10}$")
GITHUB_REGEX = re.compile(
    r"^https?://(www\.)?github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/?$"
)
LINKEDIN_REGEX = re.compile(
    r"^https?://([a-z]{2,3}\.)?linkedin\.com/(in|pub)/[A-Za-z0-9\-_%]+/?$"
)

CONFIRMATION_STATEMENT = (
    "I hereby confirm that all the details entered above are correct. "
    "I have verified the registration numbers, names, contact information and "
    "other details of every team member. I understand that after submitting this "
    "form, the team details cannot be edited."
)


def normalize_reg_no(value: str) -> str:
    return value.strip().upper()


def normalize_name(value: str) -> str:
    return " ".join(value.strip().split())


def normalize_github_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    raw_no_query = raw.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    match = re.match(
        r"^https?://(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)$",
        raw_no_query,
        re.IGNORECASE,
    )
    if match:
        return f"https://github.com/{match.group(1).lower()}"
    return raw_no_query


def normalize_linkedin_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    raw_no_query = raw.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    match = re.match(
        r"^https?://(?:[a-z]{2,3}\.)?linkedin\.com/(in|pub)/([A-Za-z0-9\-_%]+)$",
        raw_no_query,
        re.IGNORECASE,
    )
    if match:
        return f"https://www.linkedin.com/{match.group(1).lower()}/{match.group(2).lower()}"
    return raw_no_query


def names_match(name_a: str, name_b: str) -> bool:
    return normalize_name(name_a).casefold() == normalize_name(name_b).casefold()


def get_group_for_section(section: str) -> str:
    sec = section.strip().upper()
    if sec not in SECTION_TO_GROUP:
        raise ValueError(f"Invalid section '{section}'. Must be one of A1-A6.")
    return SECTION_TO_GROUP[sec]


def resolve_student_group_display(
    group_code: str | None, section: str | None
) -> str | None:
    if section:
        return get_group_for_section(section)
    if group_code:
        code = group_code.strip().upper()
        if code in GROUP_CODE_TO_DISPLAY:
            return GROUP_CODE_TO_DISPLAY[code]
        if group_code in GROUP_DISPLAY_TO_CODE:
            return group_code
    return None


def resolve_student_group_code(
    group_code: str | None, section: str | None
) -> str | None:
    display = resolve_student_group_display(group_code, section)
    return GROUP_DISPLAY_TO_CODE.get(display) if display else None


def parse_dob_ddmmyyyy(value: str) -> date:
    raw = value.strip()
    if not DOB_REGEX.match(raw):
        raise ValueError("Date of birth must be in DD-MM-YYYY format.")
    try:
        return datetime.strptime(raw, "%d-%m-%Y").date()
    except ValueError as exc:
        raise ValueError("Invalid calendar date in DD-MM-YYYY format.") from exc


def parse_flexible_dob(value: str | date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Invalid date of birth '{raw}'. Expected DD-MM-YYYY or YYYY-MM-DD."
    )


def format_dob_ddmmyyyy(dob: date) -> str:
    return dob.strftime("%d-%m-%Y")


def validate_cgpa_value(value: Decimal | float | int | str) -> Decimal:
    try:
        dec = Decimal(str(value)).quantize(Decimal("0.01"))
    except Exception as exc:
        raise ValueError("CGPA must be a valid decimal number.") from exc
    if dec < Decimal("0.00") or dec > Decimal("10.00"):
        raise ValueError("CGPA must be between 0.00 and 10.00.")
    return dec
