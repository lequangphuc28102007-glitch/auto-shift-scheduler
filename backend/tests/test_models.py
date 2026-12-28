import os
from datetime import UTC, date, datetime, time
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Assignment,
    Availability,
    Schedule,
    ShiftTemplate,
    SolverJob,
    User,
    Workspace,
)


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="Requires migrated PostgreSQL"
)
def test_assignment_constraints() -> None:
    with Session(create_engine(os.environ["TEST_DATABASE_URL"])) as db:
        owner = User(email=f"{uuid4()}@example.org", password_hash="unused")
        db.add(owner)
        db.flush()
        stores = [
            Workspace(
                owner_id=owner.id, name=name, opens_at=time(7), closes_at=time(23)
            )
            for name in ("A", "B")
        ]
        db.add_all(stores)
        db.flush()
        shifts = [
            ShiftTemplate(
                workspace_id=store.id,
                name="AM",
                start_time=time(7),
                end_time=time(12),
                required_staff=1,
            )
            for store in stores
        ]
        weeks = [
            Schedule(
                workspace_id=stores[0].id,
                week_start_date=date(2026, 1, day),
                deadline_at=datetime(2026, 1, day, tzinfo=UTC),
            )
            for day in (5, 12)
        ]
        db.add_all(shifts + weeks)
        db.flush()
        scope = {"workspace_id": stores[0].id, "schedule_id": weeks[0].id}
        staff = Availability(
            **scope,
            employee_name="An",
            edit_code_hash="unused",
            target_hours=5,
            max_hours=10,
            slots={f"2026-01-05:{shifts[0].id}": "preferred"},
        )
        db.add(staff)
        db.flush()
        slot = dict(
            **scope,
            shift_date=weeks[0].week_start_date,
            shift_template_id=shifts[0].id,
            availability_id=staff.id,
        )
        db.add(Assignment(**slot))
        db.flush()

        for invalid, sqlstate in [
            (Assignment(**slot), "23505"),
            (Assignment(**(slot | {"shift_template_id": shifts[1].id})), "23503"),
            (Assignment(**(slot | {"schedule_id": weeks[1].id})), "23503"),
            (SolverJob(workspace_id=stores[1].id, schedule_id=weeks[0].id), "23503"),
        ]:
            with pytest.raises(IntegrityError) as error, db.begin_nested():
                db.add(invalid)
                db.flush()
            assert error.value.orig.sqlstate == sqlstate
