"""Shared validation constants and helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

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

TEAM_BATCH_COUNTER_KEY = "24CSE"
TEAM_BATCH_PREFIX = "24CSE"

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

DOB_REGEX = re.compile(r"^(0[1-9]|[12][0-9]|3[01])[/-](0[1-9]|1[0-2])[/-](\d{4})$")
REG_NO_REGEX = re.compile(r"^[0-9]{5}[A-Z0-9]{5}$")
NAME_REGEX = re.compile(r"^[A-Za-z][A-Za-z .'-]{0,99}$")
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MOBILE_REGEX = re.compile(r"^[6-9][0-9]{9}$")
CGPA_REGEX = re.compile(r"^(?:10(?:\.0{1,4})?|[0-9](?:\.[0-9]{1,4})?)$")
SECTION_REGEX = re.compile(r"^(A1|A2|A3|A4|A5|A6)$")
BRANCH_REGEX = re.compile(r"^[A-Za-z][A-Za-z0-9 &()./-]{1,39}$")
YEAR_REGEX = re.compile(r"^(?:I|II|III|IV|[1-4])(?:-[12]|st|nd|rd|th)?(?:\s+Year)?$", re.IGNORECASE)
GITHUB_REGEX = re.compile(
    r"^https://(?:www\.)?github\.com/[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}/?$"
)
GITHUB_RESERVED_USERNAMES = {
    "about",
    "collections",
    "contact",
    "enterprise",
    "events",
    "explore",
    "features",
    "issues",
    "join",
    "login",
    "marketplace",
    "notifications",
    "orgs",
    "organizations",
    "pricing",
    "pulls",
    "search",
    "security",
    "settings",
    "signup",
    "sponsors",
    "team",
    "teams",
    "topics",
    "trending",
}
LINKEDIN_REGEX = re.compile(
    r"^https://(?:[a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9]/?$"
)

TERMS_VERSION = "v2.0-team-size"
ADDITIONAL_OPPORTUNITY_TEXT = (
    "All teams may also publish a Book Chapter, depending entirely on their mentor's guidance and approval."
)
TERMS_ACCEPTANCE_DECLARATION = (
    "I have read and understood the team development requirements and additional opportunity "
    "applicable to my selected team size. I agree to follow these requirements."
)
TEAM_SIZE_TERMS: dict[int, dict[str, str | None]] = {
    2: {
        "team_development": "Design and develop an application and deploy it successfully.",
        "product_development": None,
        "additional_opportunity": ADDITIONAL_OPPORTUNITY_TEXT,
    },
    3: {
        "team_development": (
            "Design, develop, and deploy an application, and also work towards obtaining a patent."
        ),
        "product_development": (
            "Transform the developed application into an industry-ready product."
        ),
        "additional_opportunity": ADDITIONAL_OPPORTUNITY_TEXT,
    },
    4: {
        "team_development": (
            "Design, develop, and deploy an application, and prepare a research publication paper."
        ),
        "product_development": None,
        "additional_opportunity": ADDITIONAL_OPPORTUNITY_TEXT,
    },
}


def get_terms_for_team_size(team_size: int) -> dict[str, str | None]:
    terms = TEAM_SIZE_TERMS.get(team_size)
    if terms is None:
        raise ValueError("Please select a valid team size (2, 3, or 4 members).")
    return terms


def build_terms_confirmation_text(team_size: int) -> str:
    terms = get_terms_for_team_size(team_size)
    parts = [
        f"[Team Size: {team_size} | Terms Version: {TERMS_VERSION}]",
        f"Team Development Requirements: {terms['team_development']}",
    ]
    if terms.get("product_development"):
        parts.append(
            f"Additional Product Development Requirement: {terms['product_development']}"
        )
    parts.append(f"Additional Opportunity: {terms['additional_opportunity']}")
    parts.append(f"Acceptance: {TERMS_ACCEPTANCE_DECLARATION}")
    return " ".join(parts)


def normalize_reg_no(value: str) -> str:
    return value.strip().upper()


def normalize_name(value: str) -> str:
    return " ".join(value.strip().split())


DUPLICATE_EMAIL_MESSAGE = (
    "This email address is already registered. Please use a different email address."
)
DUPLICATE_MOBILE_MESSAGE = (
    "This mobile number is already registered. Please use a different mobile number."
)


def normalize_email(value: str | None) -> str:
    return str(value or "").strip().lower()


def normalize_mobile(value: str | None) -> str:
    cleaned = re.sub(r"[\s\-()]+", "", str(value or "").strip())
    if cleaned.startswith("+91") and len(cleaned) == 13 and cleaned[3:].isdigit():
        cleaned = cleaned[3:]
    elif (
        cleaned.startswith("91")
        and len(cleaned) == 12
        and cleaned[2] in "6789"
        and cleaned.isdigit()
    ):
        cleaned = cleaned[2:]
    elif (
        cleaned.startswith("0")
        and len(cleaned) == 11
        and cleaned[1] in "6789"
        and cleaned.isdigit()
    ):
        cleaned = cleaned[1:]
    return cleaned


def is_valid_email(value: str | None) -> bool:
    return bool(EMAIL_REGEX.match(normalize_email(value)))


def is_valid_student_name(value: str | None) -> bool:
    cleaned = normalize_name(str(value or ""))
    return len(cleaned) >= 2 and bool(NAME_REGEX.match(cleaned))


def normalize_github_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    raw_no_query = raw.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    match = re.match(
        r"^https://(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})$",
        raw_no_query,
        re.IGNORECASE,
    )
    if match:
        return f"https://github.com/{match.group(1).lower()}"
    return raw_no_query


def is_valid_github_profile_url(value: str) -> bool:
    normalized = normalize_github_url(value)
    if not GITHUB_REGEX.match(normalized):
        return False
    username = normalized.rsplit("/", 1)[-1].lower()
    return username not in GITHUB_RESERVED_USERNAMES


def normalize_linkedin_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        return ""
    raw_no_query = raw.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    match = re.match(
        r"^https://(?:[a-z]{2,3}\.)?linkedin\.com/in/([A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9])$",
        raw_no_query,
        re.IGNORECASE,
    )
    if match:
        return f"https://www.linkedin.com/in/{match.group(1).lower()}"
    return raw_no_query


def is_valid_linkedin_profile_url(value: str) -> bool:
    normalized = normalize_linkedin_url(value)
    return bool(LINKEDIN_REGEX.match(normalized))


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
        raise ValueError("Date of birth must be in DD/MM/YYYY format.")
    fmt = "%d/%m/%Y" if "/" in raw else "%d-%m-%Y"
    try:
        parsed = datetime.strptime(raw, fmt).date()
    except ValueError as exc:
        raise ValueError("Invalid calendar date. Please enter a valid DD/MM/YYYY date.") from exc
    if parsed > date.today():
        raise ValueError("Date of birth cannot be in the future.")
    return parsed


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
    if isinstance(value, float):
        raw = f"{value:.4f}"
    else:
        raw = str(value).strip()
    if isinstance(value, str) and not CGPA_REGEX.match(raw):
        raise ValueError("CGPA must be between 0.00 and 10.00 with up to 4 decimal places.")
    try:
        dec = Decimal(raw).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    except Exception as exc:
        raise ValueError("CGPA must be a valid decimal number.") from exc
    if dec < Decimal("0.0000") or dec > Decimal("10.0000"):
        raise ValueError("CGPA must be between 0.00 and 10.00.")
    return dec


def format_cgpa_display(value: Decimal | float | int | str | None) -> str:
    if value is None or str(value).strip() == "":
        return "Not Available"
    dec = Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    text_val = f"{dec:.4f}".rstrip("0")
    if "." in text_val:
        whole, frac = text_val.split(".", 1)
        if len(frac) < 2:
            frac = frac.ljust(2, "0")
        return f"{whole}.{frac}"
    return f"{text_val}.00"


def normalize_branch(value: object | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).strip().split())
    if not cleaned:
        return None
    if not BRANCH_REGEX.match(cleaned):
        raise ValueError(f"Invalid branch '{value}'. Expected e.g. CSE.")
    return cleaned.upper() if len(cleaned) <= 5 else cleaned


def normalize_year(value: object | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).strip().split())
    if not cleaned:
        return None
    if not YEAR_REGEX.match(cleaned):
        raise ValueError(f"Invalid year '{value}'. Expected e.g. III Year or III.")
    return cleaned
