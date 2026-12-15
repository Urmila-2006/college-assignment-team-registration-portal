from datetime import date, datetime
from decimal import Decimal
import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.services.validation import (
    DOB_REGEX,
    GITHUB_REGEX,
    LINKEDIN_REGEX,
    MOBILE_REGEX,
    REG_NO_REGEX,
    VALID_GENDERS,
    VALID_SECTIONS,
    get_group_for_section,
    normalize_github_url,
    normalize_linkedin_url,
    normalize_name,
    normalize_reg_no,
    parse_dob_ddmmyyyy,
    validate_cgpa_value,
)


class StudentLoginRequest(BaseModel):
    registration_number: str = Field(..., min_length=4, max_length=32)
    password: str = Field(..., min_length=4, max_length=128)

    @field_validator("registration_number")
    @classmethod
    def clean_reg_no(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Registration number must be 4-32 alphanumeric characters."
            )
        return reg


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=4, max_length=128)

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return v.strip()


class AuthUserResponse(BaseModel):
    role: Literal["student", "admin"]
    user_id: int
    identifier: str
    name: str
    has_submitted_team: bool = False


class StudentProfileResponse(BaseModel):
    id: int
    registration_number: str
    name: str
    is_password_set: bool
    gender: str | None = None
    mobile_number: str | None = None
    email: str | None = None
    cgpa: float | None = None
    section: str | None = None
    group_name: str | None = None
    has_submitted_team: bool = False
    team_number: str | None = None
    is_team_leader: bool = False


class VerifyMemberRequest(BaseModel):
    registration_number: str = Field(..., min_length=4, max_length=32)
    student_name: str = Field(..., min_length=2, max_length=150)
    expected_group: str | None = None

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Registration number must be 4-32 alphanumeric characters."
            )
        return reg

    @field_validator("student_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return normalize_name(v)


class VerifyMemberResponse(BaseModel):
    valid: bool
    message: str
    registration_number: str
    student_name: str | None = None
    preloaded_section: str | None = None
    preloaded_group: str | None = None
    preloaded_gender: str | None = None


class TeamMemberInput(BaseModel):
    student_name: str = Field(..., min_length=2, max_length=150)
    registration_number: str = Field(..., min_length=4, max_length=32)
    gender: Literal["Male", "Female"]
    mobile_number: str = Field(..., min_length=10, max_length=20)
    email: EmailStr
    cgpa: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("10.00"))
    section: str = Field(..., min_length=2, max_length=10)
    github_url: str = Field(..., min_length=10, max_length=500)
    linkedin_url: str = Field(..., min_length=10, max_length=500)

    @field_validator("student_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        name = normalize_name(v)
        if len(name) < 2:
            raise ValueError("Student name must be at least 2 characters.")
        return name

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Registration number must be 4-32 alphanumeric characters."
            )
        return reg

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: str) -> str:
        if v not in VALID_GENDERS:
            raise ValueError("Gender must be Male or Female.")
        return v

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = re.sub(r"[\s\-]", "", v.strip())
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError("Mobile number must be exactly 10 digits.")
        return cleaned

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("cgpa")
    @classmethod
    def validate_cgpa(cls, v: Decimal) -> Decimal:
        return validate_cgpa_value(v)

    @field_validator("section")
    @classmethod
    def validate_section(cls, v: str) -> str:
        sec = v.strip().upper()
        if sec not in VALID_SECTIONS:
            raise ValueError("Section must be one of A1, A2, A3, A4, A5, A6.")
        return sec

    @field_validator("github_url")
    @classmethod
    def validate_github(cls, v: str) -> str:
        url = normalize_github_url(v)
        if not GITHUB_REGEX.match(url):
            raise ValueError(
                "GitHub profile link must be a valid https://github.com/<username> URL."
            )
        return url

    @field_validator("linkedin_url")
    @classmethod
    def validate_linkedin(cls, v: str) -> str:
        url = normalize_linkedin_url(v)
        if not LINKEDIN_REGEX.match(url):
            raise ValueError(
                "LinkedIn profile link must be a valid https://www.linkedin.com/in/<profile> URL."
            )
        return url


class TeamSubmitRequest(BaseModel):
    team_size: int = Field(..., ge=2, le=4)
    members: list[TeamMemberInput]
    terms_accepted: bool
    confirmation_text: str | None = None

    @model_validator(mode="after")
    def validate_team_shape(self) -> "TeamSubmitRequest":
        if len(self.members) != self.team_size:
            raise ValueError(
                f"Expected {self.team_size} members, but received {len(self.members)}."
            )
        if not self.terms_accepted:
            raise ValueError(
                "You must accept the confirmation statement before submitting."
            )
        reg_numbers = [m.registration_number for m in self.members]
        if len(set(reg_numbers)) != len(reg_numbers):
            raise ValueError(
                "Duplicate registration numbers are not allowed within a team."
            )
        github_urls = [m.github_url.lower() for m in self.members if m.github_url]
        if len(set(github_urls)) != len(github_urls):
            raise ValueError(
                "Duplicate GitHub profile URLs are not allowed within a team."
            )
        linkedin_urls = [m.linkedin_url.lower() for m in self.members if m.linkedin_url]
        if len(set(linkedin_urls)) != len(linkedin_urls):
            raise ValueError(
                "Duplicate LinkedIn profile URLs are not allowed within a team."
            )
        groups = {get_group_for_section(m.section) for m in self.members}
        if len(groups) != 1:
            raise ValueError(
                "All team members must belong to the same group (Group A: A1-A3, or Group B: A4-A6)."
            )
        genders = {m.gender for m in self.members}
        if "Male" not in genders or "Female" not in genders:
            raise ValueError(
                "Every team must include at least one Male and at least one Female member."
            )
        return self


class TeamMemberResponse(BaseModel):
    id: int
    member_order: int
    is_leader: bool
    student_name: str
    registration_number: str
    gender: str
    mobile_number: str
    email: str
    cgpa: float
    section: str
    group_name: str
    github_url: str
    linkedin_url: str


class TermsAcceptanceResponse(BaseModel):
    accepted: bool
    confirmation_text: str
    accepted_at: datetime


class EmailLogItem(BaseModel):
    id: int
    team_id: int
    team_number: str | None = None
    team_member_id: int
    recipient_name: str
    recipient_email: str
    subject: str
    status: str
    attempts: int
    error_message: str | None = None
    sent_at: datetime | None = None
    updated_at: datetime


class EmailDeliverySummary(BaseModel):
    total_recipients: int
    sent_count: int
    failed_count: int
    pending_count: int


class TeamEmailRetryResponse(BaseModel):
    team_id: int
    team_number: str
    total_recipients: int
    attempted_now: int
    sent_now: int
    failed_now: int
    skipped_already_sent: int
    total_sent: int
    total_failed: int
    total_pending: int


class BulkEmailRetryResponse(BaseModel):
    teams_processed: int
    sent_now: int
    failed_now: int
    skipped_already_sent: int


class AdminEmailOverviewResponse(BaseModel):
    total_emails: int
    sent_count: int
    failed_count: int
    pending_count: int
    logs: list[EmailLogItem]


class SmtpTestRequest(BaseModel):
    recipient_email: EmailStr | None = None


class SmtpTestResponse(BaseModel):
    ok: bool
    message: str
    host: str | None = None
    port: int | None = None
    use_tls: bool | None = None
    use_ssl: bool | None = None
    test_email_sent: bool = False
    recipient_email: str | None = None


class TeamClearResponse(BaseModel):
    cleared_team_number: str
    group_name: str
    released_students: list[str]
    message: str


class TeamResponse(BaseModel):
    id: int
    team_number: str
    group_name: str
    team_size: int
    leader_name: str
    leader_registration_number: str
    is_locked: bool
    submitted_at: datetime
    members: list[TeamMemberResponse]
    terms_acceptance: TermsAcceptanceResponse | None = None
    email_logs: list[EmailLogItem] = []
    email_summary: EmailDeliverySummary | None = None


class AdminStudentCreateRequest(BaseModel):
    registration_number: str = Field(..., min_length=4, max_length=32)
    name: str = Field(..., min_length=2, max_length=150)
    date_of_birth: str = Field(..., min_length=10, max_length=10)
    gender: Literal["Male", "Female"] | None = None
    mobile_number: str | None = None
    email: EmailStr | None = None
    cgpa: Decimal | None = None
    section: str | None = None
    group_name: Literal["A", "B"] | None = None

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Registration number must be 4-32 alphanumeric characters."
            )
        return reg

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return normalize_name(v)

    @field_validator("date_of_birth")
    @classmethod
    def validate_dob(cls, v: str) -> str:
        if not DOB_REGEX.match(v.strip()):
            raise ValueError("Date of birth must be in DD-MM-YYYY format.")
        parse_dob_ddmmyyyy(v.strip())
        return v.strip()

    @field_validator("mobile_number")
    @classmethod
    def clean_mobile(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = re.sub(r"[\s\-]", "", v.strip())
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError("Mobile number must be exactly 10 digits.")
        return cleaned

    @field_validator("cgpa")
    @classmethod
    def clean_cgpa(cls, v: Decimal | None) -> Decimal | None:
        if v is None:
            return None
        return validate_cgpa_value(v)

    @field_validator("section")
    @classmethod
    def clean_section(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        sec = v.strip().upper()
        if sec not in VALID_SECTIONS:
            raise ValueError("Section must be one of A1, A2, A3, A4, A5, A6.")
        return sec

    @model_validator(mode="after")
    def validate_section_group_consistency(self) -> "AdminStudentCreateRequest":
        if self.section and self.group_name:
            sec_group = get_group_for_section(self.section)
            expected_group = "Group A" if self.group_name == "A" else "Group B"
            if sec_group != expected_group:
                raise ValueError(
                    f"Section {self.section} belongs to {sec_group}, which conflicts with Group {self.group_name}."
                )
        return self


class AdminStudentListItem(BaseModel):
    id: int
    registration_number: str
    name: str
    date_of_birth: date
    is_password_set: bool
    gender: str | None = None
    mobile_number: str | None = None
    email: str | None = None
    cgpa: float | None = None
    section: str | None = None
    group_name: str | None = None
    group_display: str | None = None
    is_registered: bool
    team_number: str | None = None
    is_team_leader: bool = False
    created_at: datetime


class StudentUploadRowError(BaseModel):
    row_number: int
    registration_number: str | None = None
    error: str


class StudentUploadResponse(BaseModel):
    total_rows: int
    imported_count: int
    updated_count: int
    skipped_count: int
    failed_count: int
    group_a_count: int = 0
    group_b_count: int = 0
    errors: list[StudentUploadRowError]


class AdminDashboardStats(BaseModel):
    total_students: int
    total_teams: int
    group_a_teams: int
    group_b_teams: int
    two_member_teams: int
    three_member_teams: int
    four_member_teams: int
    students_not_registered: int
    total_registered_students: int
    email_sent_count: int = 0
    email_failed_count: int = 0
    email_pending_count: int = 0
