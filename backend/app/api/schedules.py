from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Path, Response
from redis import RedisError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, CurrentUser
from app.models import (
    Assignment,
    Availability,
    Schedule,
    ShiftSwapRequest,
    ShiftTemplate,
    SolverJob,
    Workspace,
)
from app.schemas.schedule import (
    AssignmentOut,
    AssignmentPatch,
    JobAccepted,
    JobOut,
    ScheduleCreate,
    ScheduleDetail,
    ScheduleOut,
    SwapDecision,
    SwapReceipt,
)
from app.services import notifier, queue
from app.services.assignments import can_reassign, can_swap
from app.services.schedule_xlsx import schedule_xlsx

router = APIRouter(tags=["schedules"])
ResourceId = Annotated[int, Path(alias="id", gt=0, le=2147483647)]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.post("/schedules", status_code=201, response_model=ScheduleOut)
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
    notifier.enqueue(schedule.id, data.workspace_id, "collecting")
    response.headers["Cache-Control"] = "no-store"
    return schedule


def owned_schedule(db: DB, user: CurrentUser, schedule_id: int) -> Schedule:
    schedule = db.scalar(
        select(Schedule)
        .join(Workspace)
        .where(Schedule.id == schedule_id, Workspace.owner_id == user.id)
        .with_for_update(of=Schedule)
    )
    if not schedule:
        raise HTTPException(404, "Schedule not found")
    return schedule


def schedule_with_workspace(
    db: DB, user: CurrentUser, schedule_id: int
) -> tuple[Schedule, Workspace]:
    pair = db.execute(
        select(Schedule, Workspace)
        .join(Workspace)
        .where(Schedule.id == schedule_id, Workspace.owner_id == user.id)
    ).one_or_none()
    if not pair:
        raise HTTPException(404, "Schedule not found")
    return pair[0], pair[1]


@router.get(
    "/schedules/{id}/export-xlsx",
    response_class=Response,
    responses={
        200: {"content": {XLSX: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def export_xlsx(schedule_id: ResourceId, db: DB, user: CurrentUser) -> Response:
    schedule, workspace = schedule_with_workspace(db, user, schedule_id)
    if schedule.status != "published":
        raise HTTPException(409, "Only published schedules can be exported")
    filename = f"ShiftSync-{schedule.week_start_date}.xlsx"
    return Response(
        schedule_xlsx(db, schedule, workspace.name),
        media_type=XLSX,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/schedules/{id}", response_model=ScheduleDetail)
def schedule_detail(
    schedule_id: ResourceId, db: DB, user: CurrentUser, response: Response
) -> dict:
    schedule, workspace = schedule_with_workspace(db, user, schedule_id)
    scope = {"workspace_id": workspace.id, "schedule_id": schedule.id}
    jobs = select(SolverJob).filter_by(**scope).order_by(SolverJob.id.desc()).limit(1)
    job = db.scalar(jobs)
    last_success = (
        job
        if job and job.status == "completed"
        else db.scalar(jobs.where(SolverJob.status == "completed"))
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "workspace": workspace,
        "schedule": schedule,
        "shift_templates": db.scalars(
            select(ShiftTemplate)
            .where(ShiftTemplate.workspace_id == workspace.id)
            .order_by(ShiftTemplate.start_time)
        ).all(),
        "employees": db.scalars(
            select(Availability).filter_by(**scope).order_by(Availability.id)
        ).all(),
        "assignments": db.scalars(select(Assignment).filter_by(**scope)).all(),
        "pending_swaps": db.scalars(
            select(ShiftSwapRequest)
            .filter_by(**scope, status="pending")
            .order_by(ShiftSwapRequest.id)
        ).all()
        if schedule.status == "published"
        else [],
        "job": job,
        "warnings": last_success.warnings if last_success else [],
    }


@router.patch("/schedules/{id}/swap-requests/{request_id}", response_model=SwapReceipt)
def decide_swap(
    schedule_id: ResourceId,
    request_id: Annotated[int, Path(gt=0, le=2147483647)],
    decision: SwapDecision,
    db: DB,
    user: CurrentUser,
) -> ShiftSwapRequest:
    schedule = owned_schedule(db, user, schedule_id)
    scope = {"workspace_id": schedule.workspace_id, "schedule_id": schedule.id}
    swap = db.scalar(select(ShiftSwapRequest).filter_by(**scope, id=request_id))
    if not swap:
        raise HTTPException(404, "Swap request not found")
    if schedule.status != "published" or swap.status != "pending":
        raise HTTPException(409, "Swap request is no longer pending")
    if decision.status == "approved":
        rows = db.execute(
            select(Assignment, Availability)
            .join(Availability)
            .where(
                Assignment.workspace_id == schedule.workspace_id,
                Assignment.schedule_id == schedule.id,
                Assignment.id.in_((swap.assignment_id, swap.target_assignment_id)),
            )
            .with_for_update(of=Assignment)
        )
        pairs = {a.id: (a, employee) for a, employee in rows}
        first, requester = pairs[swap.assignment_id]
        second, recipient = pairs[swap.target_assignment_id]
        if (requester.id, recipient.id) != (
            swap.requester_id,
            swap.target_id,
        ) or not can_swap(db, first, second, requester, recipient):
            raise HTTPException(409, "Shift swap conflicts with schedule")
        first.availability_id, second.availability_id = recipient.id, requester.id
    swap.status = decision.status
    db.commit()
    return swap


@router.post("/schedules/{id}/solve", status_code=202)
def solve(schedule_id: ResourceId, db: DB, user: CurrentUser) -> JobAccepted:
    schedule = owned_schedule(db, user, schedule_id)
    previous = schedule.status
    if previous not in ("collecting", "draft"):
        raise HTTPException(409, "Schedule cannot be solved now")
    workspace_id = schedule.workspace_id
    try:
        wait = queue.solve_retry_after(workspace_id)
    except RedisError as exc:
        raise HTTPException(503, "Queue unavailable") from exc
    if wait:
        raise HTTPException(
            429, "Too many solve requests", headers={"Retry-After": str(wait)}
        )

    schedule.status = "processing"
    job = SolverJob(schedule_id=schedule.id, workspace_id=workspace_id)
    db.add(job)
    db.flush()
    job_id = job.id
    # RQ may pick up the job immediately, so commit before enqueueing.
    db.commit()
    try:
        queue.enqueue_solve(job_id, workspace_id, previous)
    except RedisError as exc:
        queue.fail_job(db, job_id, workspace_id, previous, "QUEUE_ERROR")
        raise HTTPException(503, "Queue unavailable") from exc
    return JobAccepted(job_id=job_id)


@router.get("/solver-jobs/{job_id}", response_model=JobOut)
def poll(
    job_id: Annotated[int, Path(gt=0, le=2147483647)], db: DB, user: CurrentUser
) -> SolverJob:
    job = db.scalar(
        select(SolverJob)
        .join(Workspace, Workspace.id == SolverJob.workspace_id)
        .where(SolverJob.id == job_id, Workspace.owner_id == user.id)
    )
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.patch("/assignments/{id}", response_model=AssignmentOut)
def patch_assignment(
    assignment_id: ResourceId, data: AssignmentPatch, db: DB, user: CurrentUser
) -> Assignment:
    pair = db.execute(
        select(Assignment, Schedule)
        .join(Schedule, Schedule.id == Assignment.schedule_id)
        .join(Workspace, Workspace.id == Schedule.workspace_id)
        .where(
            Assignment.id == assignment_id,
            Assignment.workspace_id == Workspace.id,
            Workspace.owner_id == user.id,
        )
        .with_for_update(of=[Schedule, Assignment])
    ).one_or_none()
    if not pair:
        raise HTTPException(404, "Assignment not found")
    assignment, schedule = pair
    if schedule.status != "draft":
        raise HTTPException(409, "Only drafts can be edited")
    if data.availability_id is None and data.is_locked is None:
        raise HTTPException(422, "No changes supplied")
    if (
        data.availability_id is not None
        and data.availability_id != assignment.availability_id
    ):
        if assignment.is_locked and data.is_locked is not False:
            raise HTTPException(409, "Unlock the assignment first")
        employee = db.scalar(
            select(Availability).where(
                Availability.workspace_id == schedule.workspace_id,
                Availability.schedule_id == schedule.id,
                Availability.id == data.availability_id,
            )
        )
        if not employee:
            raise HTTPException(404, "Availability not found")
        if not can_reassign(db, assignment, employee):
            raise HTTPException(409, "Assignment conflicts with availability or hours")
        assignment.availability_id = employee.id
    if data.is_locked is not None:
        assignment.is_locked = data.is_locked
    db.commit()
    return assignment


@router.post("/schedules/{id}/publish")
def publish(schedule_id: ResourceId, db: DB, user: CurrentUser) -> dict[str, str]:
    schedule = owned_schedule(db, user, schedule_id)
    if schedule.status != "draft":
        raise HTTPException(409, "Only drafts can be published")
    workspace_id = schedule.workspace_id
    schedule.status = "published"
    db.commit()
    notifier.enqueue(schedule_id, workspace_id, "published")
    return {"status": "published"}
