import os
from datetime import UTC, datetime, timedelta

from redis import Redis
from rq import Worker
from rq.serializers import JSONSerializer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import Assignment, Availability, Schedule, ShiftTemplate
from app.services import solver
from app.services.queue import QUEUE_NAME, fail_job, processing_job


def weekly_shifts(db: Session, schedule: Schedule) -> list[solver.Shift]:
    templates = db.scalars(
        select(ShiftTemplate).where(
            ShiftTemplate.workspace_id == schedule.workspace_id, ShiftTemplate.is_active
        )
    ).all()
    return [
        solver.Shift(
            schedule.week_start_date + timedelta(days=day),
            t.id,
            t.start_time,
            t.end_time,
            t.required_staff,
        )
        for day in range(7)
        for t in templates
    ]


def run_solver(job_id: int, workspace_id: int, previous: str) -> None:
    with Session(get_engine()) as db:
        pair = processing_job(db, job_id, workspace_id)
        if not pair or pair[0].status != "queued":
            return
        job, schedule = pair
        job.status = "running"
        db.commit()

        scope = {"workspace_id": workspace_id, "schedule_id": schedule.id}
        shifts = weekly_shifts(db, schedule)
        if not shifts:
            fail_job(db, job_id, workspace_id, previous, "NO_SHIFTS")
            return
        employees = [
            solver.Employee(a.id, a.target_hours, a.max_hours, a.slots)
            for a in db.scalars(select(Availability).filter_by(**scope))
        ]
        locked = tuple(
            solver.Assignment(
                a.availability_id, f"{a.shift_date}:{a.shift_template_id}", True
            )
            for a in db.scalars(select(Assignment).filter_by(**scope, is_locked=True))
        )
        by_key = {s.key: s for s in shifts}
        if any(a.shift_key not in by_key for a in locked):
            fail_job(db, job_id, workspace_id, previous, "INFEASIBLE")
            return
        result = solver.solve(employees, shifts, locked)
        if result.status not in ("FEASIBLE", "OPTIMAL") or result.assignments is None:
            fail_job(db, job_id, workspace_id, previous, result.status)
            return

        if not processing_job(db, job_id, workspace_id):
            return
        db.execute(delete(Assignment).filter_by(**scope, is_locked=False))
        for item in result.assignments:
            if not item.is_locked:
                shift = by_key[item.shift_key]
                db.add(
                    Assignment(
                        **scope,
                        availability_id=item.availability_id,
                        shift_date=shift.shift_date,
                        shift_template_id=shift.shift_template_id,
                    )
                )
        schedule.status = "draft"
        job.status = "completed"
        job.solver_status = result.status
        job.warnings = result.warnings
        job.finished_at = datetime.now(UTC)
        db.commit()


if __name__ == "__main__":
    connection = Redis.from_url(os.environ["REDIS_URL"])
    Worker([QUEUE_NAME], connection=connection, serializer=JSONSerializer).work()
