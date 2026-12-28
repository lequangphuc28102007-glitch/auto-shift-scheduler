import os
import secrets
from datetime import UTC, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import public
from app.api.deps import current_user
from app.core.database import get_db
from app.main import app
from app.models import Schedule, ShiftTemplate, User, Workspace


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="Requires migrated PostgreSQL"
)
def test_public_registration(monkeypatch):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    with (
        engine.connect() as conn,
        conn.begin() as tx,
        Session(conn, join_transaction_mode="create_savepoint") as db,
    ):
        owner = User(
            email=f"{secrets.token_hex(8)}@example.org", password_hash="unused"
        )
        db.add(owner)
        db.flush()
        store = Workspace(
            owner_id=owner.id, name="Shop", opens_at=time(7), closes_at=time(23)
        )
        db.add(store)
        db.flush()
        template = ShiftTemplate(
            workspace_id=store.id,
            name="AM",
            start_time=time(7),
            end_time=time(12),
            required_staff=1,
        )
        db.add(template)
        db.flush()
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
        monkeypatch.setitem(app.dependency_overrides, current_user, lambda: User(id=-1))
        monkeypatch.setitem(
            app.dependency_overrides, public.limit_submissions, lambda: None
        )
        now = datetime.now(UTC)
        day = (now.date() + timedelta(days=7)).isoformat()
        body = {
            "workspace_id": store.id,
            "week_start_date": day,
            "deadline_at": (now + timedelta(days=1)).isoformat(),
        }
        with TestClient(app) as client:
            assert client.post("/schedules", json=body).status_code == 404
            monkeypatch.setitem(app.dependency_overrides, current_user, lambda: owner)
            created = client.post("/schedules", json=body)
            assert created.status_code == 201
            path = "/public/schedules/" + created.json()["share_token"]
            assert client.get(path + "x").status_code == 404
            assert client.get(path).json()["shift_templates"][0]["id"] == template.id
            url = path + "/availabilities"
            data = {
                "employee_name": "An",
                "target_hours": 5,
                "max_hours": 10,
                "slots": {f"{day}:{template.id}": "free"},
            }
            assert (
                client.post(
                    url, json=data | {"slots": {f"{day}:0": "free"}}
                ).status_code
                == 422
            )
            receipt = client.post(url, json=data)
            assert receipt.status_code == 201
            assert client.post(url, json=data).status_code == 409
            assert (
                client.post(url, json=data | {"edit_code": "wrong"}).status_code == 403
            )
            data["edit_code"] = receipt.json()["edit_code"]
            for state in ("preferred", "busy_hard"):
                data["slots"][f"{day}:{template.id}"] = state
                assert client.post(url, json=data).json() == {
                    "id": receipt.json()["id"]
                }
            schedule = db.get(Schedule, created.json()["id"])
            schedule.deadline_at = now - timedelta(minutes=1)
            db.flush()
            assert client.post(url, json=data).status_code == 410
            assert client.get(path).status_code == 410
        tx.rollback()


@pytest.mark.skipif(not os.getenv("TEST_REDIS_URL"), reason="Requires isolated Redis")
def test_rate_limit(monkeypatch):
    redis = Redis.from_url(os.environ["TEST_REDIS_URL"])
    monkeypatch.setattr(public, "redis_client", lambda: redis)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: None)
    with TestClient(app, client=(secrets.token_hex(12), 123)) as client:
        for _ in range(10):
            assert (
                client.post("/public/schedules/x/availabilities", json={}).status_code
                == 422
            )
        assert (
            client.post("/public/schedules/x/availabilities", json={}).status_code
            == 429
        )
