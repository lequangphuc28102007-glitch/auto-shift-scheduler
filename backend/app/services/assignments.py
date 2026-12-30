from datetime import datetime, timedelta
from itertools import pairwise

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Availability, ShiftTemplate


def can_reassign(
    db: Session,
    assignment: Assignment,
    employee: Availability,
    *,
    replacing_id: int | None = None,
) -> bool:
    key = f"{assignment.shift_date}:{assignment.shift_template_id}"
    if employee.slots.get(key) == "busy_hard":
        return False

    rows = db.execute(
        select(Assignment, ShiftTemplate)
        .join(ShiftTemplate, ShiftTemplate.id == Assignment.shift_template_id)
        .where(
            Assignment.workspace_id == assignment.workspace_id,
            ShiftTemplate.workspace_id == assignment.workspace_id,
            Assignment.schedule_id == assignment.schedule_id,
            (Assignment.availability_id == employee.id)
            | (Assignment.id == assignment.id),
        )
    )
    spans = []
    for row, template in rows:
        if row.id == replacing_id:
            continue
        start = datetime.combine(row.shift_date, template.start_time)
        end = datetime.combine(row.shift_date, template.end_time)
        if end < start:
            end += timedelta(days=1)
        spans.append((start, end))
    spans.sort()
    if any(start < prev_end for (_, prev_end), (start, _) in pairwise(spans)):
        return False
    return (
        sum((end - start).total_seconds() for start, end in spans)
        <= employee.max_hours * 3600
    )


def can_swap(
    db: Session,
    source: Assignment,
    target: Assignment,
    requester: Availability,
    recipient: Availability,
) -> bool:
    return (
        not source.is_locked
        and not target.is_locked
        and requester.id != recipient.id
        and source.availability_id == requester.id
        and target.availability_id == recipient.id
        and (source.shift_date, source.shift_template_id)
        != (target.shift_date, target.shift_template_id)
        and can_reassign(db, source, recipient, replacing_id=target.id)
        and can_reassign(db, target, requester, replacing_id=source.id)
    )
