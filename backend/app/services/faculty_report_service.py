from __future__ import annotations

from io import BytesIO
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session, joinedload

from app.models import Faculty, FacultyTeamAllocation, Team
from app.services.faculty_service import list_faculties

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
BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
THIN_SIDE = Side(border_style="thin", color="CBD5E1")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)


FACULTY_REPORT_DEFINITIONS: dict[str, dict[str, str]] = {
    "faculty_master": {
        "title": "Complete Faculty Master Report",
        "filename": "Faculty_Master_Report",
    },
    "subject_allocation": {
        "title": "Faculty Subject Allocation Report",
        "filename": "Faculty_Subject_Allocation_Report",
    },
    "team_allocation": {
        "title": "Faculty-wise Team Allocation Report",
        "filename": "Faculty_Team_Allocation_Report",
    },
    "two_p_teams": {
        "title": "2P Teams Allocation Report",
        "filename": "Two_P_Teams_Faculty_Report",
    },
    "three_p_teams": {
        "title": "3P Teams Allocation Report",
        "filename": "Three_P_Teams_Faculty_Report",
    },
    "four_p_teams": {
        "title": "4P Teams Allocation Report",
        "filename": "Four_P_Teams_Faculty_Report",
    },
    "unallocated_teams": {
        "title": "Unallocated Teams Report",
        "filename": "Unallocated_Teams_Report",
    },
    "faculty_workload": {
        "title": "Faculty Workload Report",
        "filename": "Faculty_Workload_Report",
    },
}


def _collect_report_dataset(
    db: Session,
    report_key: str,
    *,
    search: str | None = None,
    status_filter: str | None = None,
    has_teams: str | None = None,
    sort_by: str = "serial",
    sort_dir: str = "asc",
    faculty_id: int | None = None,
) -> tuple[str, list[str], list[list[Any]]]:
    meta = FACULTY_REPORT_DEFINITIONS.get(report_key)
    if meta is None:
        raise ValueError(f"Unknown faculty report '{report_key}'.")

    if report_key == "faculty_master":
        items = list_faculties(
            db,
            search=search,
            status_filter=status_filter,
            has_teams=has_teams,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=None,
        )
        headers = [
            "S.No",
            "Faculty ID",
            "Faculty Name",
            "Department",
            "Designation",
            "Year",
            "Semester",
            "Section",
            "Subjects Assigned",
            "Admin Responsibilities",
            "Email",
            "Mobile",
            "Status",
        ]
        rows = [
            [
                f.original_serial_number,
                f.faculty_code,
                f.name,
                f.department,
                f.designation or "-",
                f.year or "-",
                f.semester or "-",
                f.section or "-",
                f.subjects_assigned or "-",
                f.admin_responsibilities or "-",
                f.email or "-",
                f.mobile or "-",
                f.status,
            ]
            for f in items
        ]
        return meta["title"], headers, rows

    if report_key == "subject_allocation":
        items = list_faculties(
            db,
            search=search,
            status_filter=status_filter,
            sort_by="serial",
            sort_dir="asc",
            page=None,
        )
        headers = [
            "S.No",
            "Faculty ID",
            "Faculty Name",
            "Subject Slot",
            "Subject Name",
            "Year",
            "Semester",
            "Section",
            "Admin Responsibilities",
        ]
        rows: list[list[Any]] = []
        for f in items:
            if f.subjects:
                for sub in f.subjects:
                    rows.append([
                        f.original_serial_number,
                        f.faculty_code,
                        f.name,
                        f"Subject {sub.subject_order}",
                        sub.subject_name,
                        sub.year or f.year or "-",
                        sub.semester or f.semester or "-",
                        sub.section or f.section or "-",
                        f.admin_responsibilities or "-",
                    ])
            else:
                rows.append([
                    f.original_serial_number,
                    f.faculty_code,
                    f.name,
                    "-",
                    f.subjects_assigned or "-",
                    f.year or "-",
                    f.semester or "-",
                    f.section or "-",
                    f.admin_responsibilities or "-",
                ])
        return meta["title"], headers, rows

    if report_key in ("team_allocation", "faculty_workload"):
        effective_sort = "total_teams" if report_key == "faculty_workload" else sort_by
        effective_dir = "desc" if report_key == "faculty_workload" else sort_dir
        items = list_faculties(
            db,
            search=search,
            status_filter=status_filter,
            has_teams=has_teams,
            sort_by=effective_sort,
            sort_dir=effective_dir,
            page=None,
        )
        headers = [
            "S.No",
            "Faculty Name",
            "2P Teams",
            "3P Teams",
            "4P Teams",
            "Total Teams",
            "Total Students",
        ]
        rows = [
            [
                f.original_serial_number,
                f.name,
                f.two_p_teams,
                f.three_p_teams,
                f.four_p_teams,
                f.total_teams,
                f.total_students,
            ]
            for f in items
        ]
        return meta["title"], headers, rows

    if report_key in ("two_p_teams", "three_p_teams", "four_p_teams"):
        size_map = {"two_p_teams": 2, "three_p_teams": 3, "four_p_teams": 4}
        target_size = size_map[report_key]
        query = (
            db.query(Team)
            .options(
                joinedload(Team.members),
                joinedload(Team.faculty_allocation).joinedload(FacultyTeamAllocation.faculty),
            )
            .filter(Team.team_size == target_size)
        )
        if faculty_id is not None:
            query = query.filter(
                Team.faculty_allocation.has(FacultyTeamAllocation.faculty_id == faculty_id)
            )
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(Team.team_number.ilike(term))
        teams = query.order_by(Team.team_number.asc()).all()
        headers = [
            "S.No",
            "Team ID",
            "Team Size",
            "Leader Name",
            "Leader Reg. No",
            "Sections",
            "Assigned Faculty",
            "Faculty Status",
        ]
        rows = []
        for idx, t in enumerate(teams, start=1):
            members_sorted = sorted(t.members, key=lambda m: m.member_order)
            leader = next((m for m in members_sorted if m.is_leader), members_sorted[0])
            sections = ", ".join(dict.fromkeys(m.section for m in members_sorted))
            fac = t.faculty_allocation.faculty if t.faculty_allocation else None
            rows.append([
                idx,
                t.team_number,
                f"{t.team_size}P",
                leader.student_name,
                leader.registration_number,
                sections,
                fac.name if fac else "Unallocated",
                fac.status if fac else "-",
            ])
        return meta["title"], headers, rows

    # unallocated_teams
    query = (
        db.query(Team)
        .options(joinedload(Team.members))
        .filter(~Team.faculty_allocation.has())
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(Team.team_number.ilike(term))
    teams = query.order_by(Team.team_number.asc()).all()
    headers = [
        "S.No",
        "Team ID",
        "Team Size",
        "Leader Name",
        "Leader Reg. No",
        "Sections",
        "Member Names",
        "Submitted Date",
    ]
    rows = []
    for idx, t in enumerate(teams, start=1):
        members_sorted = sorted(t.members, key=lambda m: m.member_order)
        leader = next((m for m in members_sorted if m.is_leader), members_sorted[0])
        sections = ", ".join(dict.fromkeys(m.section for m in members_sorted))
        member_names = ", ".join(m.student_name for m in members_sorted)
        rows.append([
            idx,
            t.team_number,
            f"{t.team_size}P",
            leader.student_name,
            leader.registration_number,
            sections,
            member_names,
            t.submitted_at.strftime("%Y-%m-%d %H:%M") if t.submitted_at else "-",
        ])
    return meta["title"], headers, rows


def build_faculty_report_xlsx(
    db: Session,
    report_key: str,
    *,
    search: str | None = None,
    status_filter: str | None = None,
    has_teams: str | None = None,
    sort_by: str = "serial",
    sort_dir: str = "asc",
    faculty_id: int | None = None,
) -> tuple[str, bytes]:
    title, headers, rows = _collect_report_dataset(
        db,
        report_key,
        search=search,
        status_filter=status_filter,
        has_teams=has_teams,
        sort_by=sort_by,
        sort_dir=sort_dir,
        faculty_id=faculty_id,
    )
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER
    ws.row_dimensions[1].height = 26

    for r_offset, row_data in enumerate(rows, start=2):
        ws.append(row_data)
        fill = EVEN_ROW_FILL if r_offset % 2 == 0 else ODD_ROW_FILL
        for c_idx in range(1, len(headers) + 1):
            c = ws.cell(row=r_offset, column=c_idx)
            c.fill = fill
            c.font = BODY_FONT
            c.border = CELL_BORDER
            c.alignment = Alignment(
                horizontal="center" if isinstance(row_data[c_idx - 1], int) else "left",
                vertical="center",
                wrap_text=True,
            )

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(len(rows) + 1, 1)}"
    for col_idx in range(1, len(headers) + 1):
        max_len = 11.0
        for row_num in range(1, len(rows) + 2):
            val = ws.cell(row=row_num, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(float(len(str(val)) + 4), 48.0))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len

    buf = BytesIO()
    wb.save(buf)
    filename = f"{FACULTY_REPORT_DEFINITIONS[report_key]['filename']}.xlsx"
    return filename, buf.getvalue()


def _ascii_safe(text: Any) -> str:
    return str(text if text is not None else "-").encode("latin-1", "replace").decode("latin-1")


def build_faculty_report_pdf(
    db: Session,
    report_key: str,
    *,
    search: str | None = None,
    status_filter: str | None = None,
    has_teams: str | None = None,
    sort_by: str = "serial",
    sort_dir: str = "asc",
    faculty_id: int | None = None,
) -> tuple[str, bytes]:
    title, headers, rows = _collect_report_dataset(
        db,
        report_key,
        search=search,
        status_filter=status_filter,
        has_teams=has_teams,
        sort_by=sort_by,
        sort_dir=sort_dir,
        faculty_id=faculty_id,
    )

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(1, 13, 71)
    pdf.cell(
        0,
        8,
        _ascii_safe(f"Assignment Team Registration - {title}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(80, 90, 110)
    pdf.cell(
        0,
        5,
        _ascii_safe(f"Total Records: {len(rows)}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(3)

    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    col_count = max(1, len(headers))
    # Weight S.No / numeric columns narrower and text columns wider
    weights = []
    for h in headers:
        hl = h.lower()
        if hl in ("s.no", "year", "semester", "2p teams", "3p teams", "4p teams", "total teams", "total students", "team size", "status"):
            weights.append(1.0)
        elif hl in ("faculty id", "team id", "section", "sections", "mobile"):
            weights.append(1.4)
        else:
            weights.append(2.4)
    total_w = sum(weights)
    col_widths = [(usable_w * w) / total_w for w in weights]

    def draw_header() -> None:
        pdf.set_fill_color(1, 13, 71)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8)
        for h_txt, w in zip(headers, col_widths):
            pdf.cell(w, 7, _ascii_safe(h_txt)[:28], border=1, align="C", fill=True)
        pdf.ln()

    draw_header()
    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(15, 23, 42)

    for idx, row_data in enumerate(rows):
        if pdf.get_y() > pdf.h - 18:
            pdf.add_page()
            draw_header()
            pdf.set_font("Helvetica", "", 7.5)
            pdf.set_text_color(15, 23, 42)
        fill = idx % 2 == 1
        if fill:
            pdf.set_fill_color(245, 247, 252)
        for val, w in zip(row_data, col_widths):
            max_chars = max(8, int(w * 0.62))
            txt = _ascii_safe(val)
            if len(txt) > max_chars:
                txt = txt[: max_chars - 2] + ".."
            align = "C" if isinstance(val, int) else "L"
            pdf.cell(w, 6, txt, border=1, align=align, fill=fill)
        pdf.ln()

    pdf_bytes = bytes(pdf.output())
    filename = f"{FACULTY_REPORT_DEFINITIONS[report_key]['filename']}.pdf"
    return filename, pdf_bytes
