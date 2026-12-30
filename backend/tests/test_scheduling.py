import json
import os
import secrets
from datetime import UTC, date, datetime, time, timedelta
from io import BytesIO
from time import perf_counter
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from redis import Redis, RedisError
from rq import Queue, SimpleWorker
from rq.serializers import JSONSerializer
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import worker
from app.api import public
from app.api.deps import current_user
from app.core.database import get_db
from app.core.security import hasher
from app.main import app
from app.models import (
    Assignment,
    Availability,
    Schedule,
    ShiftTemplate,
    User,
    Workspace,
)
from app.services import notifier, queue, solver

pytestmark = pytest.mark.skipif(
    not (os.getenv("TEST_DATABASE_URL") and os.getenv("TEST_REDIS_URL")),
    reason="Requires isolated PostgreSQL and Redis",
)


@pytest.fixture
def scheduling_client(monkeypatch):
    monkeypatch.delenv("TELEGRAM_CHAT_IDS", raising=False)
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    redis = Redis.from_url(os.environ["TEST_REDIS_URL"])
    name = secrets.token_hex(8)
    monkeypatch.setattr(queue, "QUEUE_NAME", name)
    monkeypatch.setattr(queue, "redis_client", lambda: redis)
    jobs = Queue(name, connection=redis, serializer=JSONSerializer)

    with engine.connect() as conn, conn.begin() as tx, Session(conn) as db:
        monkeypatch.setattr(worker, "get_engine", lambda: conn)
        monkeypatch.setattr(notifier, "get_engine", lambda: conn)
        monkeypatch.setattr(queue, "get_engine", lambda: conn)

        def sessions():
            with Session(conn, join_transaction_mode="create_savepoint") as session:
                yield session

        monkeypatch.setattr(public, "redis_client", lambda: redis)
        monkeypatch.setitem(app.dependency_overrides, get_db, sessions)
        with TestClient(app, client=(name, 123)) as client:
            yield client, db, jobs
        tx.rollback()


@pytest.fixture
def setup_week(scheduling_client, monkeypatch):
    client, db, jobs = scheduling_client
    owner = User(email=f"{jobs.name}@example.org", password_hash="unused")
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
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: owner)
    return client, db, week, staff, jobs


def run_next(jobs):
    job = jobs.fetch_job(jobs.pop_job_id())
    SimpleWorker(
        [jobs], connection=jobs.connection, serializer=JSONSerializer
    ).execute_job(job, jobs)


def test_registration_to_published_schedule(scheduling_client, monkeypatch):
    client, _, jobs = scheduling_client
    monkeypatch.setenv("SECRET_KEY", secrets.token_hex(32))
    credentials = {
        "email": f"{jobs.name}@example.org",
        "password": secrets.token_urlsafe(),
    }
    assert client.post("/auth/register", json=credentials).status_code == 201
    login = client.post("/auth/login", json=credentials)
    auth = {"Authorization": "Bearer " + login.json()["access_token"]}
    store = client.post(
        "/workspaces",
        headers=auth,
        json={"name": "Shop", "opens_at": "07:00", "closes_at": "23:00"},
    )
    assert store.status_code == 201
    workspace_id = store.json()["id"]
    templates = client.put(
        f"/workspaces/{workspace_id}/shift-templates",
        headers=auth,
        json=[
            {
                "name": "AM",
                "start_time": "07:00",
                "end_time": "12:00",
                "required_staff": 1,
            }
        ],
    )
    assert templates.status_code == 200
    shift = templates.json()[0]["id"]
    now = datetime.now(UTC)
    start = now.date() + timedelta(days=7 - now.weekday())
    days = [(start + timedelta(days=i)).isoformat() for i in range(7)]
    created = client.post(
        "/schedules",
        headers=auth,
        json={
            "workspace_id": workspace_id,
            "week_start_date": days[0],
            "deadline_at": (now + timedelta(hours=1)).isoformat(),
        },
    )
    assert created.status_code == 201
    week = created.json()
    path = f"/schedules/{week['id']}"
    link = "/public/schedules/" + week["share_token"]
    assert client.get(path).status_code == 401
    assert client.get(link).json()["shift_templates"][0]["id"] == shift

    # Complementary availability, with nobody available on Sunday.
    expected = {}
    for name, available in (("An", days[:3]), ("Binh", days[3:6])):
        data = {
            "employee_name": name,
            "target_hours": 15,
            "max_hours": 15,
            "slots": {
                f"{day}:{shift}": "free" if day in available else "busy_hard"
                for day in days
            },
        }
        receipt = client.post(link + "/availabilities", json=data)
        assert receipt.status_code == 201
        assert receipt.headers["cache-control"] == "no-store"
        expected.update(dict.fromkeys(available, receipt.json()["id"]))

    view = client.get(link)
    assert view.headers["cache-control"] == "no-store"
    assert set(view.json()) == {
        "workspace_name",
        "timezone",
        "week_start_date",
        "deadline_at",
        "shift_templates",
    }

    def solve_week():
        accepted = client.post(path + "/solve", headers=auth)
        assert accepted.status_code == 202
        assert client.get(link).status_code == 410
        run_next(jobs)
        board = client.get(path, headers=auth).json()
        assert board["schedule"]["status"] == "draft"
        assert board["job"]["job_id"] == accepted.json()["job_id"]
        assert board["warnings"] == [
            {"shift_date": days[6], "shift_template_id": shift, "missing": 1}
        ]
        rows = board["assignments"]
        assert len(rows) == len(expected)
        assert {r["shift_date"]: r["availability_id"] for r in rows} == expected
        return rows

    first = solve_week()[0]
    locked = client.patch(
        f"/assignments/{first['id']}", headers=auth, json={"is_locked": True}
    )
    assert locked.json() == first | {"is_locked": True}
    draft = solve_week()
    assert locked.json() in draft
    assert client.post(path + "/publish", headers=auth).status_code == 200
    final = client.get(path, headers=auth).json()
    assert final["schedule"]["status"] == "published"
    assert {a["id"]: a for a in final["assignments"]} == {a["id"]: a for a in draft}
    assert client.post(link + "/availabilities", json=data).status_code == 410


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


def test_export_published_week(setup_week, monkeypatch):
    client, db, week, staff, _ = setup_week
    path = f"/schedules/{week.id}/export-xlsx"
    with monkeypatch.context() as m:
        m.delitem(app.dependency_overrides, current_user)
        assert client.get(path).status_code == 401
    assert client.get(path).status_code == 409
    week.status = "draft"
    staff[0].employee_name = "=Nguyễn An"
    night = ShiftTemplate(
        workspace_id=week.workspace_id,
        name="=Đêm",
        start_time=time(22),
        end_time=time(2, 30),
        required_staff=1,
    )
    db.add(night)
    db.flush()
    morning = db.scalar(
        select(ShiftTemplate).filter_by(workspace_id=week.workspace_id, name="AM")
    )
    for shift in (night, morning):
        db.add(
            Assignment(
                workspace_id=week.workspace_id,
                schedule_id=week.id,
                availability_id=staff[0].id,
                shift_date=week.week_start_date,
                shift_template_id=shift.id,
            )
        )
    db.flush()
    assert client.get(path).status_code == 409
    assert client.post(f"/schedules/{week.id}/publish").status_code == 200
    with monkeypatch.context() as m:
        m.setitem(app.dependency_overrides, current_user, lambda: User(id=-1))
        assert client.get(path).status_code == 404
    result = client.get(path)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.headers["content-type"].endswith("spreadsheetml.sheet")
    assert result.headers["content-disposition"] == (
        'attachment; filename="ShiftSync-2026-01-05.xlsx"'
    )
    sheet = load_workbook(BytesIO(result.content)).active
    assert sheet["B2"].value.date() == week.week_start_date
    assert sheet["H2"].value.date() == week.week_start_date + timedelta(days=6)
    assert sheet["A3"].value == "=Nguyễn An"
    assert sheet["A3"].data_type == "s"
    assert sheet["B3"].value == "AM 07:00–12:00\n=Đêm 22:00–02:30"
    assert sheet["I3"].value == 9.5
    assert sheet["J3"].value is None
    assert sheet["A4"].value == "Binh" and sheet["I4"].value == 0


def test_shift_swap_request_and_review(setup_week, monkeypatch):
    client, db, week, staff, _ = setup_week
    scope = {"workspace_id": week.workspace_id, "schedule_id": week.id}
    shift = db.scalar(select(ShiftTemplate).filter_by(workspace_id=week.workspace_id))
    code = secrets.token_hex(4)
    staff[0].edit_code_hash = hasher.hash(code)
    slots = []
    for day, employee in enumerate(staff):
        employee.max_hours = 5
        row = Assignment(
            **scope,
            availability_id=employee.id,
            shift_template_id=shift.id,
            shift_date=week.week_start_date + timedelta(days=day),
        )
        db.add(row)
        slots.append(
            {
                "employee_name": employee.employee_name,
                "shift_name": shift.name,
                "shift_date": row.shift_date.isoformat(),
            }
        )
    db.flush()
    link = f"/public/schedules/{week.share_token}/swap-requests"
    path = f"/schedules/{week.id}"
    data = {"source": slots[0], "target": slots[1], "edit_code": code}
    assert (
        client.post("/public/schedules/invalid/swap-requests", json=data).status_code
        == 404
    )
    assert client.post(link, json=data).status_code == 409
    week.status = "published"
    db.flush()
    assert client.post(link, json=data | {"edit_code": "wrong"}).status_code == 403
    assert client.post(link, json=data | {"workspace_id": -1}).status_code == 422
    assert client.post(link, json=data | {"target": slots[0]}).status_code == 409
    approved = {"status": "approved"}

    def owners():
        rows = client.get(path).json()["assignments"]
        return [
            a["availability_id"] for a in sorted(rows, key=lambda a: a["shift_date"])
        ]

    before = owners()
    for status in ("rejected", "approved"):
        submitted = client.post(link, json=data)
        assert submitted.status_code == 201
        request_id = submitted.json()["id"]
        assert submitted.json() == {"id": request_id, "status": "pending"}
        assert client.post(link, json=data).status_code == 409
        pending = client.get(path).json()["pending_swaps"]
        assert [s["id"] for s in pending] == [request_id]
        url = f"{path}/swap-requests/{request_id}"
        with monkeypatch.context() as m:
            m.setitem(app.dependency_overrides, current_user, lambda: User(id=-1))
            assert client.get(path).status_code == 404
            assert client.patch(url, json=approved).status_code == 404
        if status == "approved":
            row.is_locked = True
            db.flush()
            assert client.patch(url, json=approved).status_code == 409
            row.is_locked = False
            staff[0].slots = {f"{row.shift_date}:{shift.id}": "busy_hard"}
            db.flush()
            assert client.patch(url, json=approved).status_code == 409
            staff[0].slots = {}
            db.flush()
        assert owners() == before
        result = client.patch(url, json={"status": status})
        assert result.json() == {"id": request_id, "status": status}
        assert client.patch(url, json=approved).status_code == 409
        assert client.get(path).json()["pending_swaps"] == []
        assert owners() == (before[::-1] if status == "approved" else before)


def test_telegram_notifications(setup_week, monkeypatch):
    client, _, week, _, jobs = setup_week
    workspace = week.workspace_id
    token = secrets.token_urlsafe()
    monkeypatch.setenv(
        "TELEGRAM_CHAT_IDS", json.dumps({workspace: -101, workspace + 1: -102})
    )
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.setenv("PUBLIC_WEB_URL", "https://schedule.example.org/")
    telegram = Mock()
    monkeypatch.setattr(notifier, "HTTPSConnection", telegram)
    connection = telegram.return_value
    connection.getresponse.return_value.status = 200
    connection.getresponse.return_value.read.return_value = b'{"ok":true}'
    deadline = datetime.now(UTC) + timedelta(days=1)
    data = {
        "workspace_id": workspace,
        "week_start_date": (deadline.date() + timedelta(days=7)).isoformat(),
        "deadline_at": deadline.isoformat(),
    }
    response = client.post("/schedules", json=data)
    assert response.status_code == 201
    opened = response.json()
    assert client.post("/schedules", json=data).status_code == 409
    notifier.enqueue(opened["id"], workspace, "collecting")
    assert len(jobs) == 1
    assert jobs.jobs[0].args == [opened["id"], workspace, "collecting"]
    notifier.notify(opened["id"], workspace + 1, "collecting")
    notifier.notify(week.id, workspace, "collecting")  # Expired deadline.
    telegram.assert_not_called()
    run_next(jobs)
    method, path, body, _ = connection.request.call_args.args
    assert method == "POST" and path == f"/bot{token}/sendMessage"
    message = json.loads(body)
    assert message["chat_id"] == -101
    assert message["text"].endswith(
        "https://schedule.example.org/s/" + opened["share_token"]
    )
    assert message["link_preview_options"]["is_disabled"]

    path = f"/schedules/{week.id}"
    assert client.post(path + "/solve").status_code == 202
    run_next(jobs)
    assert client.post(path + "/publish").status_code == 200
    assert client.post(path + "/publish").status_code == 409
    assert len(jobs) == 1
    assert connection.request.call_count == 1
    run_next(jobs)
    assert connection.request.call_count == 2
    published = json.loads(connection.request.call_args.args[2])
    assert published["chat_id"] == -101
    assert "AM 07:00–12:00" in published["text"]
    assert "An" in published["text"] and "Binh" in published["text"]
    assert "/s/" not in published["text"]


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
