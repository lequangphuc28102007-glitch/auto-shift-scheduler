import os
import secrets
from datetime import UTC, datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from redis import Redis, RedisError
from sqlalchemy import func, or_, select

from app.api.deps import DB
from app.core.security import hasher, verify_password
from app.models import (
    Assignment,
    Availability,
    Schedule,
    ShiftSwapRequest,
    ShiftTemplate,
    Workspace,
)
from app.schemas.availability import AvailabilityInput, AvailabilityReceipt
from app.schemas.schedule import PublicSchedule, SwapCreate, SwapReceipt, SwapSlot
from app.services.assignments import can_swap

router = APIRouter(prefix="/public/schedules", tags=["public"])


@cache
def redis_client() -> Redis:
    return Redis.from_url(
        os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2
    )


def limit_submissions(request: Request) -> None:
    key = f"availability:ip:{request.client.host if request.client else 'unknown'}"
    try:
        with redis_client().pipeline() as pipe:
            count, _, ttl = pipe.incr(key).expire(key, 60, nx=True).ttl(key).execute()
    except RedisError as exc:
        raise HTTPException(503, "Registration temporarily unavailable") from exc
    if count > 10:
        raise HTTPException(
            429, "Too many submissions", headers={"Retry-After": str(max(1, ttl))}
        )


def check_open(schedule: Schedule) -> None:
    if schedule.status != "collecting" or schedule.deadline_at <= datetime.now(UTC):
        raise HTTPException(410, "Registration closed")


def open_schedule(db: DB, token: str, *, lock: bool = False) -> Schedule:
    query = select(Schedule).where(Schedule.share_token == token)
    schedule = db.scalar(query.with_for_update() if lock else query)
    if schedule is None:
        raise HTTPException(404, "Schedule not found")
    check_open(schedule)
    return schedule


def active_templates(workspace_id: int):
    return (
        select(ShiftTemplate)
        .where(ShiftTemplate.workspace_id == workspace_id, ShiftTemplate.is_active)
        .order_by(ShiftTemplate.start_time, ShiftTemplate.id)
    )


@router.get("/{share_token}")
def view_schedule(share_token: str, db: DB, response: Response) -> PublicSchedule:
    schedule = open_schedule(db, share_token)
    store = db.get(Workspace, schedule.workspace_id)
    response.headers["Cache-Control"] = "no-store"
    return PublicSchedule(
        workspace_name=store.name,
        timezone=store.timezone,
        week_start_date=schedule.week_start_date,
        deadline_at=schedule.deadline_at.astimezone(ZoneInfo(store.timezone)),
        shift_templates=list(db.scalars(active_templates(store.id))),
    )


@router.post(
    "/{share_token}/availabilities",
    dependencies=[Depends(limit_submissions)],
    response_model_exclude_none=True,
)
def submit(
    share_token: str, data: AvailabilityInput, db: DB, response: Response
) -> AvailabilityReceipt:
    # Serialize submissions to prevent duplicate inserts for the same week.
    schedule = open_schedule(db, share_token, lock=True)
    templates = db.scalars(active_templates(schedule.workspace_id)).all()
    valid = {
        f"{schedule.week_start_date + timedelta(days=d)}:{t.id}"
        for d in range(7)
        for t in templates
    }
    if not data.slots.keys() <= valid:
        raise HTTPException(422, "Invalid slot for this week")
    row = db.scalar(
        select(Availability).where(
            Availability.workspace_id == schedule.workspace_id,
            Availability.schedule_id == schedule.id,
            func.lower(Availability.employee_name) == func.lower(data.employee_name),
        )
    )
    code = None
    if data.edit_code is not None:
        if not verify_password(
            data.edit_code.get_secret_value(), row.edit_code_hash if row else None
        ):
            raise HTTPException(403, "Invalid edit code")
    elif row is not None:
        raise HTTPException(409, "Edit code required")
    else:
        code = secrets.token_hex(4)
        row = Availability(
            workspace_id=schedule.workspace_id,
            schedule_id=schedule.id,
            employee_name=data.employee_name,
            edit_code_hash=hasher.hash(code),
        )
        db.add(row)
        response.status_code = 201
    row.target_hours = data.target_hours
    row.max_hours = data.max_hours
    row.slots = data.slots
    check_open(schedule)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return AvailabilityReceipt(id=row.id, edit_code=code)


def find_slot(db: DB, schedule: Schedule, slot: SwapSlot):
    # Use the names and dates printed on the published schedule, without exposing a roster.
    matches = db.execute(
        select(Assignment, Availability)
        .join(Availability)
        .join_from(Assignment, ShiftTemplate)
        .where(
            Assignment.workspace_id == schedule.workspace_id,
            Assignment.schedule_id == schedule.id,
            Assignment.shift_date == slot.shift_date,
            ShiftTemplate.name == slot.shift_name,
            func.lower(Availability.employee_name) == func.lower(slot.employee_name),
        )
        .limit(2)
    ).all()
    return matches[0] if len(matches) == 1 else None


@router.post(
    "/{share_token}/swap-requests",
    status_code=201,
    response_model=SwapReceipt,
    dependencies=[Depends(limit_submissions)],
)
def request_swap(
    share_token: str, data: SwapCreate, db: DB, response: Response
) -> ShiftSwapRequest:
    # Serialize submissions and decisions on the same week, including reversed pairs.
    schedule = db.scalar(
        select(Schedule).where(Schedule.share_token == share_token).with_for_update()
    )
    if not schedule:
        raise HTTPException(404, "Schedule not found")
    if schedule.status != "published":
        raise HTTPException(409, "Swaps require a published schedule")
    source = find_slot(db, schedule, data.source)
    if not verify_password(
        data.edit_code.get_secret_value(), source[1].edit_code_hash if source else None
    ):
        raise HTTPException(403, "Invalid shift or edit code")
    target = find_slot(db, schedule, data.target)
    if not target:
        raise HTTPException(404, "Target shift not found")
    first, requester = source
    second, recipient = target
    if not can_swap(db, first, second, requester, recipient):
        raise HTTPException(409, "Shift swap conflicts with schedule")
    scope = {"workspace_id": schedule.workspace_id, "schedule_id": schedule.id}
    ids = (first.id, second.id)
    pending = db.scalar(
        select(ShiftSwapRequest.id)
        .filter_by(**scope, status="pending")
        .where(
            or_(
                ShiftSwapRequest.assignment_id.in_(ids),
                ShiftSwapRequest.target_assignment_id.in_(ids),
            )
        )
    )
    if pending is not None:
        raise HTTPException(409, "Shift already has a pending swap")
    swap = ShiftSwapRequest(
        **scope,
        assignment_id=first.id,
        target_assignment_id=second.id,
        requester_id=requester.id,
        target_id=recipient.id,
    )
    db.add(swap)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return swap
