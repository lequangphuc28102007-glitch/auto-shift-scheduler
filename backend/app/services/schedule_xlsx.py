import re
from datetime import datetime, timedelta
from io import BytesIO
from itertools import groupby
from operator import itemgetter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Availability, Schedule, ShiftTemplate


def schedule_xlsx(db: Session, schedule: Schedule, workspace_name: str) -> bytes:
    # Composite foreign keys scope both joins, including employees without assignments.
    rows = db.execute(
        select(
            Availability.id,
            Availability.employee_name,
            Assignment.shift_date,
            ShiftTemplate.name,
            ShiftTemplate.start_time,
            ShiftTemplate.end_time,
        )
        .select_from(Availability)
        .outerjoin(Assignment)
        .outerjoin(ShiftTemplate)
        .where(
            Availability.workspace_id == schedule.workspace_id,
            Availability.schedule_id == schedule.id,
        )
        .order_by(Availability.id, Assignment.shift_date, ShiftTemplate.start_time)
    )
    book = Workbook()
    sheet = book.active
    sheet.title = "Chấm công"
    sheet.freeze_panes = "B3"
    days = [schedule.week_start_date + timedelta(days=i) for i in range(7)]

    def text(row: int, column: int, value: str) -> None:
        cell = sheet.cell(row, column)
        cell.value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", value)
        cell.data_type = "s"  # Never interpret employee or shift names as formulas.
        cell.alignment = Alignment(wrap_text=True, vertical="center")

    sheet.merge_cells("A1:J1")
    text(1, 1, f"{workspace_name} · {days[0]:%d/%m/%Y} – {days[-1]:%d/%m/%Y}")
    sheet["A1"].font = Font(bold=True, size=14, color="075E54")
    sheet.row_dimensions[1].height = 26
    sheet.append(["Nhân viên", *days, "Giờ theo lịch", "Giờ xác nhận"])
    for cell in sheet[2]:
        sheet.column_dimensions[cell.column_letter].width = (
            28 if cell.column == 1 else 18
        )
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="087969")
        if cell.is_date:
            cell.number_format = "ddd dd/mm"

    for index, ((_, employee), shifts) in enumerate(groupby(rows, itemgetter(0, 1)), 3):
        text(index, 1, employee)
        slots = {day: [] for day in days}
        duration = timedelta()
        for _, _, day, name, start, end in shifts:
            if day is None:
                continue
            slots[day].append(f"{name} {start:%H:%M}–{end:%H:%M}")
            span = datetime.combine(day, end) - datetime.combine(day, start)
            if end < start:
                span += timedelta(days=1)
            duration += span
        for column, labels in enumerate(slots.values(), 2):
            if labels:
                text(index, column, "\n".join(labels))
        sheet.cell(index, 9, duration.total_seconds() / 3600).number_format = "0.00"
        sheet.cell(index, 10).number_format = "0.00"

    output = BytesIO()
    book.save(output)
    return output.getvalue()
