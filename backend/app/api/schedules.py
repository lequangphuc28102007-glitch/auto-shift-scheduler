from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, CurrentUser
from app.models import Schedule, Workspace
from app.schemas.schedule import ScheduleCreate, ScheduleOut

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.post("", status_code=201, response_model=ScheduleOut)
def create_schedule(
    data: ScheduleCreate, db: DB, user: CurrentUser, response: Response
) -> Schedule:
    workspace = db.scalar(
        select(Workspace).where(
            Workspace.id == data.workspace_id, Workspace.owner_id == user.id
        )
    )
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    deadline = data.deadline_at
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=ZoneInfo(workspace.timezone))
    if deadline <= datetime.now(UTC):
        raise HTTPException(422, "Deadline must be in the future")
    schedule = Schedule(
        workspace_id=workspace.id,
        week_start_date=data.week_start_date,
        deadline_at=deadline.astimezone(UTC),
    )
    db.add(schedule)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Schedule already exists") from exc
    response.headers["Cache-Control"] = "no-store"
    return schedule
