from datetime import date

from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "schedule_id", "id", name="uq_assignment_scope"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "schedule_id", "availability_id"],
            [
                "availabilities.workspace_id",
                "availabilities.schedule_id",
                "availabilities.id",
            ],
        ),
        ForeignKeyConstraint(
            ["workspace_id", "shift_template_id"],
            ["shift_templates.workspace_id", "shift_templates.id"],
        ),
        UniqueConstraint(
            "workspace_id",
            "schedule_id",
            "availability_id",
            "shift_date",
            "shift_template_id",
            name="uq_assignment_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int]
    schedule_id: Mapped[int]
    availability_id: Mapped[int]
    shift_template_id: Mapped[int]
    shift_date: Mapped[date]
    is_locked: Mapped[bool] = mapped_column(server_default=false())
