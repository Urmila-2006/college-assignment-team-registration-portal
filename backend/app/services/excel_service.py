from __future__ import annotations

from io import BytesIO
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session, joinedload

from app.models import Student, Team, TeamMember

REPORT_FILENAMES = (
    "Registered_Students.xlsx",
    "Not_Registered_Students.xlsx",
    "Two_Member_Teams.xlsx",
    "Three_Member_Teams.xlsx",
    "Four_Member_Teams.xlsx",
    "Complete_Student_Database.xlsx",
    "Complete_Team_Details.xlsx",
)

HEADER_FILL = PatternFill(
    start_color="FF010D47", end_color="FF010D47", fill_type="solid"
)
EVEN_ROW_FILL = PatternFill(
    start_color="FFF5F7FC", end_color="FFF5F7FC", fill_type="solid"
)
ODD_ROW_FILL = PatternFill(
    start_color="FFFFFFFF", end_color="FFFFFFFF", fill_type="solid"
)

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
LEADER_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
MEMBER_FONT = Font(name="Calibri", size=10, bold=False, color="1E293B")
LINK_FONT = Font(name="Calibri", size=10, underline="single", color="1D4ED8")

THIN_SIDE = Side(border_style="thin", color="CBD5E1")
TEAM_END_SIDE = Side(border_style="medium", color="64748B")

CELL_BORDER = Border(
    left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE
)


def _style_header_row(ws, headers: list[str]) -> None:
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = Border(
            left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=TEAM_END_SIDE
        )
    ws.row_dimensions[1].height = 28


def _autofit_columns(
    ws, col_count: int, total_rows: int, min_width: float = 11.0
) -> None:
    for col_idx in range(1, col_count + 1):
        max_len = min_width
        for row_num in range(1, total_rows + 1):
            val = ws.cell(row=row_num, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(float(len(str(val)) + 4), 52.0))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len


def _finalize_sheet(ws, col_count: int, total_rows: int) -> None:
    ws.views.sheetView[0].showGridLines = True
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(col_count)}{max(total_rows, 1)}"
    _autofit_columns(ws, col_count, max(total_rows, 1))


def _apply_hyperlink_if_url(cell) -> None:
    url_val = str(cell.value or "").strip()
    if url_val.startswith("http"):
        cell.hyperlink = url_val
        cell.font = LINK_FONT


def _to_xlsx_bytes(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_registered_students_excel_bytes(db: Session) -> bytes:
    headers = [
        "S.No",
        "Batch Number",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "Email Address",
        "Mobile Number",
        "Team ID",
        "Team Leader",
        "Team Size",
        "CGPA",
        "GitHub Profile URL",
        "LinkedIn Profile URL",
    ]
    members = (
        db.query(TeamMember)
        .join(Team, TeamMember.team_id == Team.id)
        .options(
            joinedload(TeamMember.student),
            joinedload(TeamMember.team).joinedload(Team.leader),
        )
        .order_by(Team.team_number.asc(), TeamMember.member_order.asc())
        .all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Registered_Students"
    _style_header_row(ws, headers)

    seen_student_ids: set[int] = set()
    row_num = 2
    serial = 1
    for m in members:
        if m.student_id in seen_student_ids:
            continue
        seen_student_ids.add(m.student_id)
        team = m.team
        leader_name = team.leader.name if team and team.leader else ""
        batch_no = m.student.batch_number if m.student else ""
        ws.append(
            [
                serial,
                batch_no,
                m.registration_number,
                m.student_name,
                m.gender,
                m.section,
                m.email,
                m.mobile_number,
                team.team_number if team else "",
                leader_name,
                team.team_size if team else None,
                float(m.cgpa),
                m.github_url,
                m.linkedin_url,
            ]
        )
        fill = EVEN_ROW_FILL if serial % 2 == 1 else ODD_ROW_FILL
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_num, column=col_idx)
            cell.fill = fill
            cell.font = LEADER_FONT if m.is_leader and col_idx == 4 else MEMBER_FONT
            cell.border = CELL_BORDER
            cell.alignment = Alignment(
                horizontal="center" if col_idx in (1, 2, 3, 5, 6, 8, 9, 11, 12) else "left",
                vertical="center",
            )
            if col_idx == 12:
                cell.number_format = "0.00"
            elif col_idx in (13, 14):
                _apply_hyperlink_if_url(cell)
        ws.row_dimensions[row_num].height = 20
        serial += 1
        row_num += 1

    _finalize_sheet(ws, len(headers), row_num - 1)
    return _to_xlsx_bytes(wb)


def build_not_registered_students_excel_bytes(db: Session) -> bytes:
    headers = [
        "S.No",
        "Batch Number",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "Registration Status",
    ]
    unregistered = (
        db.query(Student)
        .outerjoin(TeamMember, TeamMember.student_id == Student.id)
        .filter(TeamMember.id.is_(None))
        .order_by(Student.batch_number.asc(), Student.registration_number.asc())
        .all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Not_Registered_Students"
    _style_header_row(ws, headers)

    seen_regs: set[str] = set()
    row_num = 2
    serial = 1
    for s in unregistered:
        if s.registration_number in seen_regs:
            continue
        seen_regs.add(s.registration_number)
        ws.append(
            [
                serial,
                s.batch_number,
                s.registration_number,
                s.name,
                s.gender or "",
                s.section or "",
                "Not Registered",
            ]
        )
        fill = EVEN_ROW_FILL if serial % 2 == 1 else ODD_ROW_FILL
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_num, column=col_idx)
            cell.fill = fill
            cell.font = MEMBER_FONT
            cell.border = CELL_BORDER
            cell.alignment = Alignment(
                horizontal="left" if col_idx == 4 else "center",
                vertical="center",
            )
        ws.row_dimensions[row_num].height = 20
        serial += 1
        row_num += 1

    _finalize_sheet(ws, len(headers), row_num - 1)
    return _to_xlsx_bytes(wb)


def build_team_size_excel_bytes(db: Session, team_size: int) -> bytes:
    headers = ["Team ID", "Team Leader", "Team Size"]
    for idx in range(1, team_size + 1):
        prefix = f"Member {idx}"
        headers.extend(
            [
                f"{prefix} Batch Number",
                f"{prefix} Registration Number",
                f"{prefix} Name",
                f"{prefix} Gender",
                f"{prefix} Section",
                f"{prefix} Email",
                f"{prefix} Mobile Number",
                f"{prefix} CGPA",
                f"{prefix} GitHub URL",
                f"{prefix} LinkedIn URL",
            ]
        )

    teams = (
        db.query(Team)
        .options(
            joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(Team.leader),
        )
        .filter(Team.team_size == team_size)
        .order_by(Team.team_number.asc())
        .all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = f"{team_size}_Member_Teams"
    _style_header_row(ws, headers)

    row_num = 2
    for t_idx, team in enumerate(teams, start=1):
        members_sorted = sorted(team.members, key=lambda m: m.member_order)
        leader_name = team.leader.name if team.leader else (
            members_sorted[0].student_name if members_sorted else ""
        )
        row_values: list[object] = [team.team_number, leader_name, team.team_size]
        url_col_indices: list[int] = []
        cgpa_col_indices: list[int] = []

        for m in members_sorted[:team_size]:
            base_col = len(row_values) + 1
            row_values.extend(
                [
                    m.student.batch_number if m.student else "",
                    m.registration_number,
                    m.student_name,
                    m.gender,
                    m.section,
                    m.email,
                    m.mobile_number,
                    float(m.cgpa),
                    m.github_url,
                    m.linkedin_url,
                ]
            )
            cgpa_col_indices.append(base_col + 7)
            url_col_indices.extend([base_col + 8, base_col + 9])

        ws.append(row_values)
        fill = EVEN_ROW_FILL if t_idx % 2 == 1 else ODD_ROW_FILL
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_num, column=col_idx)
            cell.fill = fill
            cell.font = LEADER_FONT if col_idx == 1 else MEMBER_FONT
            cell.border = CELL_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if col_idx in cgpa_col_indices and cell.value is not None:
                cell.number_format = "0.00"
            elif col_idx in url_col_indices:
                cell.alignment = Alignment(horizontal="left", vertical="center")
                _apply_hyperlink_if_url(cell)
        ws.row_dimensions[row_num].height = 21
        row_num += 1

    _finalize_sheet(ws, len(headers), row_num - 1)
    return _to_xlsx_bytes(wb)


def build_complete_student_database_excel_bytes(db: Session) -> bytes:
    headers = [
        "S.No",
        "Batch Number",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "Date of Birth",
        "Registration Status",
    ]
    students = (
        db.query(Student)
        .options(joinedload(Student.team_membership))
        .order_by(Student.batch_number.asc(), Student.registration_number.asc())
        .all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Complete_Student_Database"
    _style_header_row(ws, headers)

    row_num = 2
    for idx, s in enumerate(students, start=1):
        status_label = "Registered" if s.team_membership is not None else "Not Registered"
        ws.append(
            [
                idx,
                s.batch_number,
                s.registration_number,
                s.name,
                s.gender or "",
                s.section or "",
                s.date_of_birth.strftime("%d/%m/%Y") if s.date_of_birth else "",
                status_label,
            ]
        )
        fill = EVEN_ROW_FILL if idx % 2 == 1 else ODD_ROW_FILL
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_num, column=col_idx)
            cell.fill = fill
            cell.font = MEMBER_FONT
            cell.border = CELL_BORDER
            cell.alignment = Alignment(
                horizontal="left" if col_idx == 4 else "center",
                vertical="center",
            )
        ws.row_dimensions[row_num].height = 20
        row_num += 1

    _finalize_sheet(ws, len(headers), row_num - 1)
    return _to_xlsx_bytes(wb)


def build_complete_team_details_excel_bytes(db: Session) -> bytes:
    headers = [
        "Team ID",
        "Team Leader",
        "Team Size",
        "Registration Date",
        "Member Role",
        "Batch Number",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "Email Address",
        "Mobile Number",
        "CGPA",
        "GitHub Profile URL",
        "LinkedIn Profile URL",
    ]
    teams = (
        db.query(Team)
        .options(
            joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(Team.leader),
        )
        .order_by(Team.team_number.asc())
        .all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Complete_Team_Details"
    _style_header_row(ws, headers)

    current_row = 2
    for t_idx, team in enumerate(teams):
        members_sorted = sorted(team.members, key=lambda m: m.member_order)
        if not members_sorted:
            continue
        fill = EVEN_ROW_FILL if t_idx % 2 == 0 else ODD_ROW_FILL
        leader_name = team.leader.name if team.leader else members_sorted[0].student_name
        reg_date = team.submitted_at.strftime("%d/%m/%Y %H:%M") if team.submitted_at else ""
        team_start_row = current_row
        team_end_row = current_row + len(members_sorted) - 1

        for m_idx, m in enumerate(members_sorted):
            is_first = m_idx == 0
            is_last = m_idx == len(members_sorted) - 1
            ws.append(
                [
                    team.team_number if is_first else None,
                    leader_name if is_first else None,
                    team.team_size if is_first else None,
                    reg_date if is_first else None,
                    "Team Leader" if m.is_leader else f"Member {m.member_order}",
                    m.student.batch_number if m.student else "",
                    m.registration_number,
                    m.student_name,
                    m.gender,
                    m.section,
                    m.email,
                    m.mobile_number,
                    float(m.cgpa),
                    m.github_url,
                    m.linkedin_url,
                ]
            )
            bottom_side = TEAM_END_SIDE if is_last else THIN_SIDE
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=current_row, column=col_idx)
                cell.fill = fill
                cell.font = LEADER_FONT if col_idx == 1 or m.is_leader else MEMBER_FONT
                cell.border = Border(
                    left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=bottom_side
                )
                cell.alignment = Alignment(
                    horizontal="left" if col_idx in (2, 8, 11, 14, 15) else "center",
                    vertical="center",
                )
                if col_idx == 13:
                    cell.number_format = "0.00"
                elif col_idx in (14, 15):
                    _apply_hyperlink_if_url(cell)
            ws.row_dimensions[current_row].height = 20
            current_row += 1

        if team_end_row > team_start_row:
            for merge_col in (1, 2, 3, 4):
                ws.merge_cells(
                    start_row=team_start_row,
                    start_column=merge_col,
                    end_row=team_end_row,
                    end_column=merge_col,
                )
                c = ws.cell(row=team_start_row, column=merge_col)
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.font = LEADER_FONT

    _finalize_sheet(ws, len(headers), current_row - 1)
    return _to_xlsx_bytes(wb)


REPORT_BUILDERS = {
    "Registered_Students.xlsx": build_registered_students_excel_bytes,
    "Not_Registered_Students.xlsx": build_not_registered_students_excel_bytes,
    "Two_Member_Teams.xlsx": lambda db: build_team_size_excel_bytes(db, 2),
    "Three_Member_Teams.xlsx": lambda db: build_team_size_excel_bytes(db, 3),
    "Four_Member_Teams.xlsx": lambda db: build_team_size_excel_bytes(db, 4),
    "Complete_Student_Database.xlsx": build_complete_student_database_excel_bytes,
    "Complete_Team_Details.xlsx": build_complete_team_details_excel_bytes,
}


def build_report_bytes(db: Session, report_name: str) -> bytes:
    builder = REPORT_BUILDERS.get(report_name)
    if builder is None:
        raise ValueError(f"Unknown report '{report_name}'.")
    return builder(db)


def build_all_reports_zip(db: Session) -> bytes:
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename in REPORT_FILENAMES:
            zf.writestr(filename, build_report_bytes(db, filename))
    return zip_buffer.getvalue()
