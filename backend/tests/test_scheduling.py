import os
import secrets
from datetime import UTC, date, datetime, time
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from redis import Redis, RedisError
from rq import Queue, SimpleWorker
from rq.serializers import JSONSerializer
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import worker
from app.api.deps import current_user
from app.core.database import get_db
from app.main import app
from app.models import (
    Assignment,
    Availability,
    Schedule,
    ShiftTemplate,
    User,
    Workspace,
)
from app.services import queue, solver

pytestmark = pytest.mark.skipif(
    not (os.getenv("TEST_DATABASE_URL") and os.getenv("TEST_REDIS_URL")),
    reason="Requires isolated PostgreSQL and Redis",
)


@pytest.fixture
def setup_week(monkeypatch):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    redis = Redis.from_url(os.environ["TEST_REDIS_URL"])
    name = secrets.token_hex(8)
    monkeypatch.setattr(queue, "QUEUE_NAME", name)
    monkeypatch.setattr(queue, "redis_client", lambda: redis)
    jobs = Queue(name, connection=redis, serializer=JSONSerializer)

    with engine.connect() as conn, conn.begin() as tx, Session(conn) as db:
        monkeypatch.setattr(worker, "get_engine", lambda: conn)
        monkeypatch.setattr(queue, "get_engine", lambda: conn)

        def sessions():
            with Session(conn, join_transaction_mode="create_savepoint") as session:
                yield session

        owner = User(email=f"{name}@example.org", password_hash="unused")
        db.add(owner)
        db.flush()
        store = Workspace(
            owner_id=owner.id, name="Shop", opens_at=time(7), closes_at=time(23)
        )
        db.add(store)
        db.flush()
        week = Schedule(
            workspace_id=store.id,
            week_start_date=date(2026, 1, 5),
            deadline_at=datetime.now(UTC),
        )
        shift = ShiftTemplate(
            workspace_id=store.id,
            name="AM",
            start_time=time(7),
            end_time=time(12),
            required_staff=1,
        )
        db.add_all([week, shift])
        db.flush()
        staff = [
            Availability(
                workspace_id=store.id,
                schedule_id=week.id,
                employee_name=n,
                target_hours=5,
                max_hours=10,
                slots={},
                edit_code_hash="unused",
            )
            for n in ("An", "Binh")
        ]
        db.add_all(staff)
        db.flush()
        monkeypatch.setitem(app.dependency_overrides, get_db, sessions)
        monkeypatch.setitem(app.dependency_overrides, current_user, lambda: owner)
        with TestClient(app) as client:
            yield client, db, week, staff, jobs
        tx.rollback()


def run_next(jobs):
    job = jobs.fetch_job(jobs.pop_job_id())
    SimpleWorker(
        [jobs], connection=jobs.connection, serializer=JSONSerializer
    ).execute_job(job, jobs)


def test_solve_lock_and_publish(setup_week, monkeypatch):
    client, db, week, staff, jobs = setup_week
    path = f"/schedules/{week.id}"
    assert client.post(path + "/publish").status_code == 409
    response = client.post(path + "/solve")
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    poll = f"/solver-jobs/{job_id}"
    assert client.post(path + "/solve").status_code == 409
    worker.run_solver(job_id, -1, "collecting")
    assert client.get(poll).json()["status"] == "queued"
    run_next(jobs)
    start = perf_counter()
    result = client.get(poll).json()
    assert perf_counter() - start < 0.2
    assert result["status"] == "completed"
    assert sum(w["missing"] for w in result["warnings"]) == 3
    rows = db.scalars(select(Assignment).where(Assignment.schedule_id == week.id)).all()
    assert len(rows) == 4
    detail = client.get(path).json()
    assert len(detail["assignments"]) == 4
    assert len(detail["employees"]) == 2
    assert "edit_code_hash" not in detail["employees"][0]
    assert detail["warnings"] == result["warnings"]
    assert detail["job"]["job_id"] == job_id
    assert client.get("/workspaces").json()[0]["id"] == week.workspace_id
    weeks = f"/workspaces/{week.workspace_id}/schedules"
    assert client.get(weeks).json()[0]["id"] == week.id
    row = rows[0]
    patch = f"/assignments/{row.id}"
    other = next(e for e in staff if e.id != row.availability_id)
    change = {"availability_id": other.id}
    assert client.patch(patch, json=change).status_code == 409
    other.max_hours = 15
    other.slots = {f"{row.shift_date}:{row.shift_template_id}": "busy_hard"}
    db.flush()
    assert client.patch(patch, json=change).status_code == 409
    other.slots = {}
    db.flush()
    assert client.patch(patch, json=change | {"is_locked": True}).json()["is_locked"]
    with monkeypatch.context() as m:
        m.setitem(app.dependency_overrides, current_user, lambda: User(id=-1))
        assert client.get(poll).status_code == 404
        assert client.get(path).status_code == 404
        assert client.get(weeks).status_code == 404
        assert client.get("/workspaces").json() == []
        assert client.patch(patch, json={"is_locked": False}).status_code == 404
        for suffix in ("/solve", "/publish"):
            assert client.post(path + suffix).status_code == 404
    assert client.post(path + "/solve").status_code == 202
    run_next(jobs)
    db.refresh(row)
    assert row.is_locked and row.availability_id == other.id
    assert client.post(path + "/publish").json() == {"status": "published"}
    assert client.patch(patch, json={"is_locked": False}).status_code == 409
    assert client.post(path + "/solve").status_code == 409


def test_worker_failure_restores_collecting(setup_week, monkeypatch):
    client, db, week, _, jobs = setup_week

    def broken_solver(*args):
        raise RuntimeError("solver failed")

    monkeypatch.setattr(solver, "solve", broken_solver)
    job_id = client.post(f"/schedules/{week.id}/solve").json()["job_id"]
    run_next(jobs)
    result = client.get(f"/solver-jobs/{job_id}").json()
    assert result["status"] == "failed" and result["solver_status"] == "ERROR"
    db.refresh(week)
    assert week.status == "collecting"


@pytest.mark.parametrize("status", ["INFEASIBLE", "UNKNOWN"])
def test_no_solution_preserves_draft(setup_week, monkeypatch, status):
    client, db, week, _, jobs = setup_week
    url = f"/schedules/{week.id}/solve"
    assert client.post(url).status_code == 202
    run_next(jobs)
    ids = select(Assignment.id).where(Assignment.schedule_id == week.id)
    before = set(db.scalars(ids))
    assert before
    monkeypatch.setattr(solver, "solve", lambda *_: solver.Result(status, None, []))
    job_id = client.post(url).json()["job_id"]
    run_next(jobs)
    result = client.get(f"/solver-jobs/{job_id}").json()
    assert result["status"] == "failed" and result["solver_status"] == status
    db.refresh(week)
    assert week.status == "draft" and set(db.scalars(ids)) == before


def test_queue_down_and_rate_limit(setup_week, monkeypatch):
    client, db, week, _, _ = setup_week

    def unavailable(*args):
        raise RedisError

    monkeypatch.setattr(queue, "enqueue_solve", unavailable)
    url = f"/schedules/{week.id}/solve"
    for _ in range(5):
        assert client.post(url).status_code == 503
    assert client.post(url).status_code == 429
    db.refresh(week)
    assert week.status == "collecting"
