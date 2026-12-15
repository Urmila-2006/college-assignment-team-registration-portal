from __future__ import annotations

from io import BytesIO
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.models import Student, Team, TeamMember
from app.services.validation import resolve_student_group_code

REPORT_SPECS: dict[str, tuple[str, int]] = {
    "Group_A_2_Members.xlsx": ("Group A", 2),
    "Group_A_3_Members.xlsx": ("Group A", 3),
    "Group_A_4_Members.xlsx": ("Group A", 4),
    "Group_B_2_Members.xlsx": ("Group B", 2),
    "Group_B_3_Members.xlsx": ("Group B", 3),
    "Group_B_4_Members.xlsx": ("Group B", 4),
}

NOT_REGISTERED_REPORT_NAME = "Not_Registered_Students.xlsx"

STATUS_REPORT_SPECS: dict[str, tuple[str, str]] = {
    "Group_A_Registered_Students.xlsx": ("Group A", "registered"),
    "Group_A_Not_Registered_Students.xlsx": ("Group A", "unregistered"),
    "Group_B_Registered_Students.xlsx": ("Group B", "registered"),
    "Group_B_Not_Registered_Students.xlsx": ("Group B", "unregistered"),
}

STATUS_REPORT_HEADERS = [
    "S.No",
    "Student Name",
    "Registration Number",
    "Gender",
    "Mobile Number",
    "Email ID",
    "CGPA",
    "Group",
    "Section",
    "LinkedIn Profile",
    "GitHub Profile",
    "Team Number",
    "Team Leader Name",
    "Team Size",
    "Registration Status",
]

STATUS_REPORT_MIN_WIDTHS = [
    8.0,
    26.0,
    22.0,
    10.0,
    16.0,
    30.0,
    9.0,
    12.0,
    11.0,
    46.0,
    36.0,
    15.0,
    24.0,
    11.0,
    17.0,
]

# Exact column order matching uploaded Group_B_2_Members.xlsx layout (A..J)
REGISTERED_HEADERS = [
    "Team Number",
    "Student Name",
    "Registration Number",
    "Mobile Number",
    "Email ID",
    "Gender",
    "CGPA",
    "Section",
    "GitHub Link",
    "LinkedIn Link",
]

REGISTERED_MIN_WIDTHS = [15.0, 28.0, 23.0, 17.0, 31.0, 10.0, 9.0, 11.0, 36.0, 52.0]

NOT_REGISTERED_HEADERS = [
    "S.No",
    "Student Name",
    "Registration Number",
    "Mobile Number",
    "Email ID",
    "Gender",
    "CGPA",
    "Section",
    "Group",
    "Registration Status",
]

NOT_REGISTERED_MIN_WIDTHS = [10.0, 28.0, 23.0, 17.0, 31.0, 10.0, 9.0, 12.0, 14.0, 18.0]

# Group color palettes (Green theme for Group A, Orange theme for Group B)
GROUP_THEMES: dict[str, dict[str, PatternFill]] = {
    "Group A": {
        "header": PatternFill(
            start_color="FF166534", end_color="FF166534", fill_type="solid"
        ),
        "even": PatternFill(
            start_color="FFF0FDF4", end_color="FFF0FDF4", fill_type="solid"
        ),
        "odd": PatternFill(
            start_color="FFFFFFFF", end_color="FFFFFFFF", fill_type="solid"
        ),
    },
    "Group B": {
        "header": PatternFill(
            start_color="FFC2410C", end_color="FFC2410C", fill_type="solid"
        ),
        "even": PatternFill(
            start_color="FFFFF7ED", end_color="FFFFF7ED", fill_type="solid"
        ),
        "odd": PatternFill(
            start_color="FFFFFFFF", end_color="FFFFFFFF", fill_type="solid"
        ),
    },
}

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
LEADER_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
MEMBER_FONT = Font(name="Calibri", size=10, bold=False, color="1E293B")
LINK_FONT = Font(name="Calibri", size=10, underline="single", color="1D4ED8")

THIN_SIDE = Side(border_style="thin", color="CBD5E1")
TEAM_END_SIDE = Side(border_style="medium", color="64748B")


def _style_header_row(ws, headers: list[str], header_fill: PatternFill) -> None:
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = Border(
            left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=TEAM_END_SIDE
        )
    ws.row_dimensions[1].height = 25.95


def _autofit_columns(
    ws, min_widths: list[float], total_rows: int
) -> None:
    for col_idx, min_w in enumerate(min_widths, start=1):
        max_len = min_w
        for row_num in range(1, total_rows + 1):
            val = ws.cell(row=row_num, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(float(len(str(val)) + 4), 56.0))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len


def build_excel_report_bytes(
    db: Session, group_name: str, team_size: int
) -> bytes:
    teams = (
        db.query(Team)
        .options(joinedload(Team.members))
        .filter(Team.group_name == group_name, Team.team_size == team_size)
        .order_by(Team.team_number.asc())
        .all()
    )

    theme = GROUP_THEMES[group_name]
    wb = Workbook()
    ws = wb.active
    ws.title = f"{group_name.replace(' ', '_')}_{team_size}_Members"
    ws.views.sheetView[0].showGridLines = True

    _style_header_row(ws, REGISTERED_HEADERS, theme["header"])

    current_row = 2
    for team_idx, team in enumerate(teams):
        members_sorted = sorted(team.members, key=lambda m: m.member_order)
        team_fill = theme["even"] if team_idx % 2 == 0 else theme["odd"]
        team_start_row = current_row
        team_end_row = current_row + len(members_sorted) - 1

        for m_idx, member in enumerate(members_sorted):
            is_first_member = m_idx == 0
            is_last_member = m_idx == len(members_sorted) - 1
            student_display = (
                f"{member.student_name} (Leader)"
                if member.is_leader
                else member.student_name
            )
            row_values = [
                team.team_number if is_first_member else None,
                student_display,
                member.registration_number,
                member.mobile_number,
                member.email,
                member.gender,
                float(member.cgpa),
                member.section,
                member.github_url,
                member.linkedin_url,
            ]
            ws.append(row_values)

            row_font = LEADER_FONT if member.is_leader else MEMBER_FONT
            bottom_side = TEAM_END_SIDE if is_last_member else THIN_SIDE

            for col_idx in range(1, len(REGISTERED_HEADERS) + 1):
                cell = ws.cell(row=current_row, column=col_idx)
                cell.fill = team_fill
                cell.font = LEADER_FONT if col_idx == 1 else row_font
                cell.border = Border(
                    left=THIN_SIDE,
                    right=THIN_SIDE,
                    top=THIN_SIDE,
                    bottom=bottom_side,
                )
                if col_idx in (1, 3, 4, 6, 7, 8):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

                if col_idx == 7:
                    cell.number_format = "0.00"
                elif col_idx in (9, 10):
                    url_val = str(cell.value or "")
                    if url_val.startswith("http"):
                        cell.hyperlink = url_val
                        cell.font = LINK_FONT

            ws.row_dimensions[current_row].height = 19.95
            current_row += 1

        # Merge Team Number cell vertically across all member rows of the team
        if team_end_row > team_start_row:
            ws.merge_cells(
                start_row=team_start_row,
                start_column=1,
                end_row=team_end_row,
                end_column=1,
            )
        merged_team_cell = ws.cell(row=team_start_row, column=1)
        merged_team_cell.alignment = Alignment(
            horizontal="center", vertical="center"
        )
        merged_team_cell.font = LEADER_FONT

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = (
        f"A1:{get_column_letter(len(REGISTERED_HEADERS))}{max(current_row - 1, 1)}"
    )
    _autofit_columns(ws, REGISTERED_MIN_WIDTHS, max(current_row - 1, 1))

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _populate_not_registered_sheet(
    ws, students: list[Student], group_label: str, theme_key: str
) -> None:
    theme = GROUP_THEMES[theme_key]
    ws.views.sheetView[0].showGridLines = True
    _style_header_row(ws, NOT_REGISTERED_HEADERS, theme["header"])

    current_row = 2
    for idx, student in enumerate(students, start=1):
        row_fill = theme["even"] if idx % 2 == 1 else theme["odd"]
        row_values = [
            idx,
            student.name,
            student.registration_number,
            student.mobile_number or "",
            student.email or "",
            student.gender or "",
            float(student.cgpa) if student.cgpa is not None else None,
            student.section or "",
            group_label,
            "Not Registered",
        ]
        ws.append(row_values)

        for col_idx in range(1, len(NOT_REGISTERED_HEADERS) + 1):
            cell = ws.cell(row=current_row, column=col_idx)
            cell.fill = row_fill
            cell.font = MEMBER_FONT
            cell.border = Border(
                left=THIN_SIDE,
                right=THIN_SIDE,
                top=THIN_SIDE,
                bottom=THIN_SIDE,
            )
            if col_idx in (1, 3, 4, 6, 7, 8, 9, 10):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            if col_idx == 7 and cell.value is not None:
                cell.number_format = "0.00"

        ws.row_dimensions[current_row].height = 19.95
        current_row += 1

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = (
        f"A1:{get_column_letter(len(NOT_REGISTERED_HEADERS))}{max(current_row - 1, 1)}"
    )
    _autofit_columns(ws, NOT_REGISTERED_MIN_WIDTHS, max(current_row - 1, 1))


def build_not_registered_students_excel_bytes(db: Session) -> bytes:
    unregistered = (
        db.query(Student)
        .outerjoin(TeamMember, TeamMember.student_id == Student.id)
        .filter(TeamMember.id.is_(None))
        .order_by(Student.registration_number.asc())
        .all()
    )

    group_a_students: list[Student] = []
    group_b_students: list[Student] = []

    for s in unregistered:
        code = resolve_student_group_code(s.group_name, s.section)
        if code == "A":
            group_a_students.append(s)
        elif code == "B":
            group_b_students.append(s)

    wb = Workbook()
    ws_a = wb.active
    ws_a.title = "Group A"
    _populate_not_registered_sheet(ws_a, group_a_students, "Group A", "Group A")

    ws_b = wb.create_sheet(title="Group B")
    _populate_not_registered_sheet(ws_b, group_b_students, "Group B", "Group B")

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_group_status_excel_bytes(
    db: Session, group_name: str, status_kind: str
) -> bytes:
    """Build Group A/B Registered or Not Registered Students Excel workbook."""
    theme = GROUP_THEMES[group_name]
    group_code = "A" if group_name == "Group A" else "B"

    wb = Workbook()
    ws = wb.active
    sheet_label = "Registered" if status_kind == "registered" else "Not_Registered"
    ws.title = f"{group_name.replace(' ', '_')}_{sheet_label}"
    ws.views.sheetView[0].showGridLines = True

    _style_header_row(ws, STATUS_REPORT_HEADERS, theme["header"])

    current_row = 2
    if status_kind == "registered":
        members = (
            db.query(TeamMember)
            .join(Team, TeamMember.team_id == Team.id)
            .options(joinedload(TeamMember.team).joinedload(Team.leader))
            .filter(Team.group_name == group_name)
            .order_by(Team.team_number.asc(), TeamMember.member_order.asc())
            .all()
        )
        for idx, member in enumerate(members, start=1):
            team = member.team
            leader_name = team.leader.name if team and team.leader else ""
            row_fill = theme["even"] if idx % 2 == 1 else theme["odd"]
            ws.append(
                [
                    idx,
                    member.student_name,
                    member.registration_number,
                    member.gender,
                    member.mobile_number,
                    member.email,
                    float(member.cgpa) if member.cgpa is not None else None,
                    group_name,
                    member.section,
                    member.linkedin_url,
                    member.github_url,
                    team.team_number if team else "",
                    leader_name,
                    team.team_size if team else None,
                    "Registered",
                ]
            )
            for col_idx in range(1, len(STATUS_REPORT_HEADERS) + 1):
                cell = ws.cell(row=current_row, column=col_idx)
                cell.fill = row_fill
                cell.font = LEADER_FONT if member.is_leader and col_idx == 2 else MEMBER_FONT
                cell.border = Border(
                    left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE
                )
                if col_idx in (1, 3, 4, 5, 7, 8, 9, 12, 14, 15):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                if col_idx == 7 and cell.value is not None:
                    cell.number_format = "0.00"
                elif col_idx in (10, 11):
                    url_val = str(cell.value or "")
                    if url_val.startswith("http"):
                        cell.hyperlink = url_val
                        cell.font = LINK_FONT
            ws.row_dimensions[current_row].height = 19.95
            current_row += 1
    else:
        sections = ("A1", "A2", "A3") if group_code == "A" else ("A4", "A5", "A6")
        group_values = ("A", "GROUP A") if group_code == "A" else ("B", "GROUP B")
        unregistered = (
            db.query(Student)
            .outerjoin(TeamMember, TeamMember.student_id == Student.id)
            .filter(TeamMember.id.is_(None))
            .filter(
                or_(
                    func.upper(func.trim(func.coalesce(Student.group_name, ""))).in_(
                        group_values
                    ),
                    func.upper(func.trim(func.coalesce(Student.section, ""))).in_(
                        sections
                    ),
                )
            )
            .order_by(Student.registration_number.asc())
            .all()
        )
        for idx, student in enumerate(unregistered, start=1):
            row_fill = theme["even"] if idx % 2 == 1 else theme["odd"]
            ws.append(
                [
                    idx,
                    student.name,
                    student.registration_number,
                    student.gender or "",
                    student.mobile_number or "",
                    student.email or "",
                    float(student.cgpa) if student.cgpa is not None else None,
                    group_name,
                    student.section or "",
                    "",
                    "",
                    "—",
                    "—",
                    "—",
                    "Not Registered",
                ]
            )
            for col_idx in range(1, len(STATUS_REPORT_HEADERS) + 1):
                cell = ws.cell(row=current_row, column=col_idx)
                cell.fill = row_fill
                cell.font = MEMBER_FONT
                cell.border = Border(
                    left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE
                )
                if col_idx in (1, 3, 4, 5, 7, 8, 9, 12, 13, 14, 15):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                if col_idx == 7 and cell.value is not None:
                    cell.number_format = "0.00"
            ws.row_dimensions[current_row].height = 19.95
            current_row += 1

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = (
        f"A1:{get_column_letter(len(STATUS_REPORT_HEADERS))}{max(current_row - 1, 1)}"
    )
    _autofit_columns(ws, STATUS_REPORT_MIN_WIDTHS, max(current_row - 1, 1))

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_all_reports_zip(db: Session) -> bytes:
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename, (group_name, team_size) in REPORT_SPECS.items():
            xlsx_bytes = build_excel_report_bytes(db, group_name, team_size)
            zf.writestr(filename, xlsx_bytes)
        for filename, (group_name, status_kind) in STATUS_REPORT_SPECS.items():
            xlsx_bytes = build_group_status_excel_bytes(db, group_name, status_kind)
            zf.writestr(filename, xlsx_bytes)
        zf.writestr(
            NOT_REGISTERED_REPORT_NAME,
            build_not_registered_students_excel_bytes(db),
        )
    return zip_buffer.getvalue()
