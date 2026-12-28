import os
from datetime import UTC, datetime
from functools import cache

from redis import Redis
from rq import Callback, Queue
from rq.serializers import JSONSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import Schedule, SolverJob

QUEUE_NAME = "solver_jobs"


@cache
def redis_client() -> Redis:
    return Redis.from_url(
        os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2
    )


def solve_retry_after(workspace_id: int) -> int:
    key = f"solve:workspace:{workspace_id}"
    with redis_client().pipeline() as pipe:
        count, _, ttl = pipe.incr(key).expire(key, 60, nx=True).ttl(key).execute()
    return max(ttl, 1) if count > 5 else 0


def enqueue_solve(job_id: int, workspace_id: int, previous: str) -> None:
    queue = Queue(QUEUE_NAME, connection=redis_client(), serializer=JSONSerializer)
    queue.enqueue(
        "app.worker.run_solver",
        job_id,
        workspace_id,
        previous,
        job_timeout=60,
        on_failure=Callback(on_failure),
    )


def on_failure(job, connection, *exc_info) -> None:
    with Session(get_engine()) as db:
        fail_job(db, *job.args)


def processing_job(db: Session, job_id: int, workspace_id: int):
    return db.execute(
        select(SolverJob, Schedule)
        .join(Schedule, Schedule.id == SolverJob.schedule_id)
        .where(
            SolverJob.id == job_id,
            SolverJob.workspace_id == workspace_id,
            Schedule.workspace_id == workspace_id,
            Schedule.status == "processing",
            SolverJob.status.in_(("queued", "running")),
        )
        .with_for_update()
    ).one_or_none()


def fail_job(
    db: Session, job_id: int, workspace_id: int, previous: str, reason: str = "ERROR"
) -> None:
    pair = processing_job(db, job_id, workspace_id)
    if pair:
        job, schedule = pair
        job.status = "failed"
        job.solver_status = reason
        job.finished_at = datetime.now(UTC)
        schedule.status = previous
        db.commit()
