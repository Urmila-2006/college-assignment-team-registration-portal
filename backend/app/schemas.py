from datetime import date, datetime
from decimal import Decimal
import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.services.validation import (
    DOB_REGEX,
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    EMAIL_REGEX,
    GITHUB_REGEX,
    LINKEDIN_REGEX,
    MOBILE_REGEX,
    REG_NO_REGEX,
    TERMS_VERSION,
    VALID_GENDERS,
    VALID_SECTIONS,
    build_terms_confirmation_text,
    get_group_for_section,
    is_valid_email,
    is_valid_github_profile_url,
    is_valid_linkedin_profile_url,
    is_valid_student_name,
    normalize_email,
    normalize_github_url,
    normalize_linkedin_url,
    normalize_mobile,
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
                "Enter a valid 10-character registration number (e.g., 24091A0501)."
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
    cgpa_display: str = "Not Available"
    branch: str | None = None
    year: str | None = None
    section: str | None = None
    group_name: str | None = None
    has_submitted_team: bool = False
    team_number: str | None = None
    is_team_leader: bool = False


class VerifyMemberRequest(BaseModel):
    registration_number: str = Field(..., min_length=4, max_length=32)
    student_name: str | None = Field(default=None, max_length=150)
    expected_group: str | None = None

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Enter a valid 10-character registration number (e.g., 24091A0501)."
            )
        return reg

    @field_validator("student_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = normalize_name(v)
        return cleaned or None


class CheckContactRequest(BaseModel):
    registration_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    mobile_number: str | None = Field(default=None, max_length=25)

    @field_validator("registration_number")
    @classmethod
    def clean_reg_no(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return normalize_reg_no(v)


class CheckContactResponse(BaseModel):
    email_available: bool = True
    email_message: str | None = None
    mobile_available: bool = True
    mobile_message: str | None = None


class VerifyMemberResponse(BaseModel):
    valid: bool
    message: str
    registration_number: str
    student_name: str | None = None
    preloaded_section: str | None = None
    preloaded_group: str | None = None
    preloaded_gender: str | None = None
    preloaded_cgpa: float | None = None
    preloaded_cgpa_display: str | None = None
    preloaded_branch: str | None = None
    preloaded_year: str | None = None
    already_registered: bool = False
    not_found: bool = False


class TeamMemberInput(BaseModel):
    student_name: str | None = Field(default=None, max_length=150)
    registration_number: str = Field(..., min_length=4, max_length=32)
    gender: Literal["Male", "Female"] | None = None
    mobile_number: str = Field(..., min_length=10, max_length=20)
    email: EmailStr
    cgpa: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("10.00"))
    branch: str | None = Field(default=None, max_length=40)
    year: str | None = Field(default=None, max_length=20)
    section: str | None = Field(default=None, max_length=10)
    github_url: str = Field(..., min_length=10, max_length=500)
    linkedin_url: str = Field(..., min_length=10, max_length=500)

    @field_validator("student_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        name = normalize_name(v)
        if not name:
            return None
        if not is_valid_student_name(name):
            raise ValueError(
                "Student name must contain valid alphabetic characters (letters, spaces, ., ', -)."
            )
        return name

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Enter a valid 10-character registration number (e.g., 24091A0501)."
            )
        return reg

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if v not in VALID_GENDERS:
            raise ValueError("Gender must be Male or Female.")
        return v

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = normalize_mobile(v)
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError(
                "Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: EmailStr) -> str:
        cleaned = normalize_email(str(v))
        if not is_valid_email(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned

    @field_validator("cgpa")
    @classmethod
    def validate_cgpa(cls, v: Decimal | None) -> Decimal | None:
        if v is None:
            return None
        return validate_cgpa_value(v)

    @field_validator("section")
    @classmethod
    def validate_section(cls, v: str | None) -> str | None:
        if v is None or not str(v).strip():
            return None
        sec = v.strip().upper()
        if sec not in VALID_SECTIONS:
            raise ValueError("Section must be one of A1, A2, A3, A4, A5, A6.")
        return sec

    @field_validator("github_url")
    @classmethod
    def validate_github(cls, v: str) -> str:
        url = normalize_github_url(v)
        if not is_valid_github_profile_url(url):
            raise ValueError(
                "GitHub profile URL must be a valid https://github.com/<username> link (repositories and websites are not allowed)."
            )
        return url

    @field_validator("linkedin_url")
    @classmethod
    def validate_linkedin(cls, v: str) -> str:
        url = normalize_linkedin_url(v)
        if not is_valid_linkedin_profile_url(url):
            raise ValueError(
                "LinkedIn profile URL must be a valid https://www.linkedin.com/in/<username>/ link."
            )
        return url


class TeamSubmitRequest(BaseModel):
    team_size: int = Field(..., ge=2, le=4)
    members: list[TeamMemberInput]
    terms_accepted: bool
    terms_version: str | None = None
    confirmation_text: str | None = None

    @model_validator(mode="after")
    def validate_team_shape(self) -> "TeamSubmitRequest":
        if len(self.members) != self.team_size:
            raise ValueError(
                f"Expected {self.team_size} members, but received {len(self.members)}."
            )
        if self.terms_accepted is not True:
            raise ValueError(
                "Please accept the Terms & Conditions applicable to your selected team size before proceeding."
            )
        if (
            self.terms_version is not None
            and self.terms_version.strip() != TERMS_VERSION
        ):
            raise ValueError(
                "Terms & Conditions version is outdated. Please review and accept the current terms."
            )
        expected_confirmation = build_terms_confirmation_text(self.team_size)
        if (
            self.confirmation_text is not None
            and self.confirmation_text.strip() != expected_confirmation
        ):
            raise ValueError(
                "Terms & Conditions acceptance does not match the selected team size. Please review and accept again."
            )
        reg_numbers = [m.registration_number for m in self.members]
        if len(set(reg_numbers)) != len(reg_numbers):
            raise ValueError(
                "Duplicate registration numbers are not allowed within a team."
            )
        emails = [normalize_email(m.email) for m in self.members if m.email]
        if len(set(emails)) != len(emails):
            raise ValueError(DUPLICATE_EMAIL_MESSAGE)
        mobiles = [normalize_mobile(m.mobile_number) for m in self.members if m.mobile_number]
        if len(set(mobiles)) != len(mobiles):
            raise ValueError(DUPLICATE_MOBILE_MESSAGE)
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
    cgpa: float | None = None
    cgpa_display: str = "Not Available"
    branch: str | None = None
    year: str | None = None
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
    primary_provider: str = "RESEND"
    fallback_provider: str | None = None
    provider_used: str | None = None
    provider_message_id: str | None = None
    status: str
    attempts: int
    error_message: str | None = None
    sent_at: datetime | None = None
    delivered_at: datetime | None = None
    last_webhook_event_type: str | None = None
    last_webhook_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime


class EmailDeliverySummary(BaseModel):
    total_recipients: int
    sent_count: int
    accepted_count: int = 0
    delivered_count: int = 0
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
    eligible_students_count: int = 0
    sent_count: int
    accepted_count: int = 0
    delivered_count: int = 0
    bounced_count: int = 0
    failed_count: int
    pending_count: int
    total: int = 0
    page: int = 1
    page_size: int = 25
    total_pages: int = 1
    resend_status: str = "UNCONFIGURED"
    has_resend_api_key: bool = False
    has_webhook_secret: bool = False
    sender_email: str | None = None
    sender_domain: str | None = None
    reply_to_email: str | None = None
    domain_verification_warning: str | None = None
    primary_provider: str = "RESEND"
    last_successful_at: datetime | None = None
    logs: list[EmailLogItem]


class EmailConfigStatusResponse(BaseModel):
    sender_email: str | None = None
    sender_name: str = "Assignment Team Registration Portal"
    sender_domain: str | None = None
    reply_to_email: str | None = None
    has_resend_api_key: bool = False
    has_webhook_secret: bool = False
    primary_provider: Literal["RESEND"] = "RESEND"
    resend_status: str = "UNCONFIGURED"
    config_status: str = "UNCONFIGURED"
    domain_verification_warning: str | None = None
    source: str = "environment"
    updated_at: datetime | None = None


class EmailConfigUpdateRequest(BaseModel):
    sender_email: str | None = Field(default=None, max_length=255)
    sender_name: str | None = Field(default=None, max_length=255)
    reply_to_email: str | None = Field(default=None, max_length=255)
    resend_api_key: str | None = Field(default=None, max_length=500)

    @field_validator("resend_api_key")
    @classmethod
    def validate_resend_key(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not cleaned.startswith("re_"):
            raise ValueError("Resend API key must start with 're_'.")
        return cleaned

    @field_validator("sender_email")
    @classmethod
    def validate_sender_email(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Enter a valid sender email address.")
        domain = cleaned.rsplit("@", 1)[1].lower()
        if domain in {"gmail.com", "googlemail.com"}:
            raise ValueError(
                "Gmail addresses (@gmail.com) cannot be used as the Resend sender address. "
                "Use an address on your verified Resend domain, and put your Gmail address in Reply-To."
            )
        return cleaned

    @field_validator("reply_to_email")
    @classmethod
    def validate_reply_to_email(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Enter a valid Reply-To email address.")
        return cleaned


class ResendTestRequest(BaseModel):
    recipient_email: EmailStr | None = None


class ResendTestResponse(BaseModel):
    ok: bool
    message: str
    test_email_sent: bool = False
    recipient_email: str | None = None
    provider_message_id: str | None = None


class ResendVerifyResponse(BaseModel):
    ok: bool
    message: str
    resend_configured: bool = False
    has_resend_api_key: bool = False
    has_webhook_secret: bool = False
    sender_email: str | None = None
    reply_to_email: str | None = None


class TeamClearResponse(BaseModel):
    cleared_team_number: str
    group_name: str
    released_students: list[str]
    message: str


class ClearAllTeamsResponse(BaseModel):
    cleared_teams_count: int
    cleared_allocations_count: int
    released_students_count: int
    message: str


class TeamResponse(BaseModel):
    id: int
    team_number: str
    group_name: str
    team_size: int
    leader_name: str
    leader_registration_number: str
    allocated_faculty_id: int | None = None
    allocated_faculty_name: str | None = None
    allocated_faculty_code: str | None = None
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
    branch: str | None = None
    year: str | None = None
    section: str | None = None
    group_name: Literal["A", "B"] | None = None

    @field_validator("registration_number")
    @classmethod
    def clean_reg(cls, v: str) -> str:
        reg = normalize_reg_no(v)
        if not REG_NO_REGEX.match(reg):
            raise ValueError(
                "Enter a valid 10-character registration number (e.g., 24091A0501)."
            )
        return reg

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        name = normalize_name(v)
        if not is_valid_student_name(name):
            raise ValueError(
                "Student name must contain valid alphabetic characters (letters, spaces, ., ', -)."
            )
        return name

    @field_validator("date_of_birth")
    @classmethod
    def validate_dob(cls, v: str) -> str:
        if not DOB_REGEX.match(v.strip()):
            raise ValueError("Date of birth must be in DD/MM/YYYY format.")
        parse_dob_ddmmyyyy(v.strip())
        return v.strip()

    @field_validator("mobile_number")
    @classmethod
    def clean_mobile(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = normalize_mobile(v)
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError(
                "Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr | None) -> str | None:
        if v is None:
            return None
        cleaned = normalize_email(str(v))
        if not cleaned:
            return None
        if not is_valid_email(cleaned):
            raise ValueError("Enter a valid email address.")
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
    cgpa_display: str = "Not Available"
    branch: str | None = None
    year: str | None = None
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


class StudentImportChangePreview(BaseModel):
    registration_number: str
    name: str
    action: Literal["INSERT", "UPDATE", "DELETE"]
    section: str | None = None
    branch: str | None = None
    year: str | None = None
    previous_cgpa: float | None = None
    new_cgpa: float | None = None
    previous_cgpa_display: str | None = None
    new_cgpa_display: str | None = None
    changed_fields: list[str] = []


class StudentUploadResponse(BaseModel):
    filename: str | None = None
    dry_run: bool = False
    total_rows: int
    imported_count: int
    updated_count: int
    skipped_count: int
    unchanged_count: int = 0
    duplicate_count: int = 0
    invalid_count: int = 0
    failed_count: int
    manual_verification_count: int = 0
    removed_count: int = 0
    group_a_count: int = 0
    group_b_count: int = 0
    errors: list[StudentUploadRowError]
    manual_verification_rows: list[StudentUploadRowError] = []
    preview_changes: list[StudentImportChangePreview] = []


class StudentDataFileInfo(BaseModel):
    found: bool
    filename: str | None = None
    relative_path: str | None = None
    size_bytes: int | None = None
    modified_at: datetime | None = None
    file_hash: str | None = None
    is_new_or_modified: bool = False


class StudentImportLogItem(BaseModel):
    id: int
    admin_username: str
    filename: str
    file_hash: str | None = None
    source_type: str
    status: str
    total_rows: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    invalid_count: int
    duplicate_count: int
    manual_verification_count: int
    created_at: datetime


class StudentDataManagementOverview(BaseModel):
    data_directory: str
    total_students_in_db: int
    students_with_cgpa: int
    students_without_cgpa: int
    latest_data_file: StudentDataFileInfo
    last_import: StudentImportLogItem | None = None
    recent_logs: list[StudentImportLogItem] = []


class AdminDashboardStats(BaseModel):
    total_students: int
    total_teams: int
    two_member_teams: int
    three_member_teams: int
    four_member_teams: int
    students_not_registered: int
    total_registered_students: int
    portal_status: str = "RUNNING"
    team_selection_status: str = "RUNNING"
    faculty_selection_status: str = "RUNNING"
    email_sent_count: int = 0
    email_failed_count: int = 0
    email_pending_count: int = 0
    total_faculty: int = 0
    active_faculty: int = 0
    total_allocated_teams: int = 0
    unallocated_teams: int = 0
    total_students_under_faculty: int = 0


class PortalAvailabilityResponse(BaseModel):
    portal_status: str
    available: bool
    message: str | None = None
    team_selection_status: str = "RUNNING"
    faculty_selection_status: str = "RUNNING"
    faculty_selection_available: bool = True
    faculty_selection_message: str | None = None


class ServerAuditLogItem(BaseModel):
    id: int
    admin_username: str
    action: str
    status: str
    deployment_id: str | None = None
    service_id: str | None = None
    details: str | None = None
    created_at: datetime


class ServerStatusResponse(BaseModel):
    status: str
    portal_status: str
    team_selection_status: str = "RUNNING"
    faculty_selection_status: str = "RUNNING"
    health_status: str
    configured: bool
    can_start: bool = True
    can_stop: bool
    faculty_can_start: bool = True
    faculty_can_stop: bool = True
    can_start_independently: bool
    provider: str = "Application Controller"
    environment_configured: bool
    service_configured: bool
    controller_configured: bool
    database_protected: bool
    last_started_at: datetime | None = None
    last_stopped_at: datetime | None = None
    faculty_last_started_at: datetime | None = None
    faculty_last_stopped_at: datetime | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None
    active_deployment_id: str | None = None
    active_deployment_status: str | None = None
    message: str
    faculty_message: str = ""
    limitation_notice: str | None = None
    audit_logs: list[ServerAuditLogItem] = []


class ServerActionResponse(BaseModel):
    ok: bool
    action: str
    status: str
    message: str
    server_target: str = "team_selection"
    team_selection_status: str | None = None
    faculty_selection_status: str | None = None
    deployment_id: str | None = None
    timestamp: datetime


class FacultySubjectItem(BaseModel):
    id: int | None = None
    subject_order: int
    subject_name: str
    year: str | None = None
    semester: str | None = None
    section: str | None = None


class FacultySummaryItem(BaseModel):
    id: int
    faculty_code: str
    original_serial_number: int
    name: str
    department: str
    designation: str | None = None
    subjects_assigned: str | None = None
    year: str | None = None
    semester: str | None = None
    section: str | None = None
    admin_responsibilities: str | None = None
    email: str | None = None
    mobile: str | None = None
    status: Literal["Active", "Inactive"]
    two_p_teams: int = 0
    three_p_teams: int = 0
    four_p_teams: int = 0
    total_teams: int = 0
    total_students: int = 0
    max_teams: int = 4
    allocated_teams: int = 0
    remaining_slots: int = 4
    subjects: list[FacultySubjectItem] = []
    created_at: datetime
    updated_at: datetime


class FacultyAllocatedTeamItem(BaseModel):
    allocation_id: int
    team_id: int
    team_number: str
    team_size: int
    group_name: str
    leader_name: str
    leader_registration_number: str
    is_locked: bool
    allocated_by: str
    allocated_at: datetime
    submitted_at: datetime
    members: list[TeamMemberResponse] = []


class FacultyDetailResponse(FacultySummaryItem):
    assigned_teams: list[FacultyAllocatedTeamItem] = []


class FacultyCreateRequest(BaseModel):
    original_serial_number: int | None = Field(default=None, ge=1, le=9999)
    faculty_code: str | None = Field(default=None, max_length=20)
    name: str = Field(..., min_length=2, max_length=150)
    department: str = Field(default="CSE", min_length=2, max_length=80)
    designation: str | None = Field(default=None, max_length=120)
    subjects_assigned: str | None = Field(default=None, max_length=1000)
    year: str | None = Field(default=None, max_length=40)
    semester: str | None = Field(default=None, max_length=40)
    section: str | None = Field(default=None, max_length=80)
    admin_responsibilities: str | None = Field(default=None, max_length=1000)
    email: EmailStr | None = None
    mobile: str | None = Field(default=None, max_length=20)
    status: Literal["Active", "Inactive"] = "Active"
    max_teams: int = Field(default=4, ge=0, le=50)
    subjects: list[FacultySubjectItem] = []

    @field_validator("faculty_code")
    @classmethod
    def clean_faculty_code(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = re.sub(r"\s+", "", v.strip()).upper()
        if not cleaned:
            return None
        if not re.match(r"^[A-Z0-9][A-Z0-9_-]{1,19}$", cleaned):
            raise ValueError(
                "Faculty ID must be 2-20 characters using letters, numbers, '-' or '_'."
            )
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_faculty_name(cls, v: str) -> str:
        cleaned = normalize_name(v)
        if not cleaned:
            raise ValueError("Faculty name is required.")
        if len(cleaned) < 2 or not re.match(r"^[A-Za-z][A-Za-z .',()&-]{1,149}$", cleaned):
            raise ValueError(
                "Enter a valid faculty name (starts with a letter, at least 2 characters)."
            )
        return cleaned

    @field_validator("department")
    @classmethod
    def clean_department(cls, v: str) -> str:
        cleaned = normalize_name(v)
        return cleaned or "CSE"

    @field_validator("email")
    @classmethod
    def clean_faculty_email(cls, v: EmailStr | None) -> str | None:
        if v is None:
            return None
        cleaned = normalize_email(str(v))
        if cleaned and not is_valid_email(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned or None

    @field_validator("mobile")
    @classmethod
    def clean_faculty_mobile(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = normalize_mobile(v)
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError("Enter a valid 10-digit Indian mobile number starting with 6-9.")
        return cleaned


class FacultyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=80)
    designation: str | None = Field(default=None, max_length=120)
    subjects_assigned: str | None = Field(default=None, max_length=1000)
    year: str | None = Field(default=None, max_length=40)
    semester: str | None = Field(default=None, max_length=40)
    section: str | None = Field(default=None, max_length=80)
    admin_responsibilities: str | None = Field(default=None, max_length=1000)
    email: EmailStr | None = None
    mobile: str | None = Field(default=None, max_length=20)
    status: Literal["Active", "Inactive"] | None = None
    subjects: list[FacultySubjectItem] | None = None
    two_p_teams: int | None = Field(default=None, ge=0, le=999)
    three_p_teams: int | None = Field(default=None, ge=0, le=999)
    four_p_teams: int | None = Field(default=None, ge=0, le=999)
    max_teams: int | None = Field(default=None, ge=0, le=50)

    @field_validator("name")
    @classmethod
    def clean_opt_faculty_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = normalize_name(v)
        if not cleaned:
            raise ValueError("Faculty name cannot be empty.")
        if len(cleaned) < 2 or not re.match(r"^[A-Za-z][A-Za-z .',()&-]{1,149}$", cleaned):
            raise ValueError(
                "Enter a valid faculty name (starts with a letter, at least 2 characters)."
            )
        return cleaned

    @field_validator("department")
    @classmethod
    def clean_opt_department(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return normalize_name(v) or None

    @field_validator("email")
    @classmethod
    def clean_opt_email(cls, v: EmailStr | None) -> str | None:
        if v is None:
            return None
        cleaned = normalize_email(str(v))
        if cleaned and not is_valid_email(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned or None

    @field_validator("mobile")
    @classmethod
    def clean_opt_mobile(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = normalize_mobile(v)
        if not MOBILE_REGEX.match(cleaned):
            raise ValueError("Enter a valid 10-digit Indian mobile number starting with 6-9.")
        return cleaned


class FacultyTeamCountsUpdateRequest(BaseModel):
    two_p_teams: int = Field(..., ge=0, le=999)
    three_p_teams: int = Field(..., ge=0, le=999)
    four_p_teams: int = Field(..., ge=0, le=999)
    max_teams: int | None = Field(default=None, ge=0, le=50)


class FacultyTeamAssignRequest(BaseModel):
    faculty_id: int = Field(..., ge=1)
    team_id: int = Field(..., ge=1)
    reason: str | None = Field(default=None, max_length=500)


class FacultyTeamReassignRequest(BaseModel):
    new_faculty_id: int = Field(..., ge=1)
    reason: str | None = Field(default=None, max_length=500)


class AllocationHistoryItem(BaseModel):
    id: int
    team_id: int | None = None
    team_number: str
    previous_faculty_id: int | None = None
    previous_faculty_name: str | None = None
    new_faculty_id: int | None = None
    new_faculty_name: str | None = None
    action: str
    reason: str | None = None
    changed_by: str
    changed_at: datetime


class FacultyImportResponse(BaseModel):
    total_rows_read: int
    imported_count: int
    updated_count: int
    skipped_count: int
    missing_serial_numbers: list[int] = []
    errors: list[str] = []


class FacultyDashboardOverview(BaseModel):
    total_faculty: int
    active_faculty: int
    inactive_faculty: int
    assigned_faculty: int = 0
    total_registered_teams: int = 0
    total_allocated_teams: int
    unallocated_teams: int
    total_two_p_teams: int
    total_three_p_teams: int
    total_four_p_teams: int
    total_students_under_faculty: int
    faculty_without_teams: list[FacultySummaryItem] = []
    faculty_workload: list[FacultySummaryItem] = []
    missing_serial_numbers: list[int] = []


class FacultyGuideOptionItem(BaseModel):
    id: int
    faculty_code: str
    original_serial_number: int
    name: str
    department: str
    designation: str | None = None
    max_teams: int
    allocated_teams: int
    remaining_slots: int
    is_full: bool


class FacultyGuideSelectionInfo(BaseModel):
    team_number: str
    team_size: int
    faculty_id: int
    faculty_name: str
    faculty_department: str
    faculty_designation: str | None = None
    allocated_at: datetime
    members: list[TeamMemberResponse] = []


class StudentFacultyGuideStatusResponse(BaseModel):
    server_available: bool
    already_selected: bool
    message: str | None = None
    team: TeamResponse
    selection: FacultyGuideSelectionInfo | None = None
    faculties: list[FacultyGuideOptionItem] = []


class StudentFacultyGuideSelectRequest(BaseModel):
    faculty_id: int = Field(..., ge=1)


class StudentFacultyGuideSelectResponse(BaseModel):
    ok: bool = True
    message: str
    selection: FacultyGuideSelectionInfo
