from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ShiftSwapRequest(Base):
    __tablename__ = "shift_swap_requests"
    __table_args__ = (
        *(
            ForeignKeyConstraint(
                ["workspace_id", "schedule_id", column],
                [f"{table}.workspace_id", f"{table}.schedule_id", f"{table}.id"],
            )
            for column, table in (
                ("assignment_id", "assignments"),
                ("target_assignment_id", "assignments"),
                ("requester_id", "availabilities"),
                ("target_id", "availabilities"),
            )
        ),
        CheckConstraint(
            "assignment_id <> target_assignment_id AND requester_id <> target_id",
            name="swap_distinct",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="swap_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int]
    schedule_id: Mapped[int]
    assignment_id: Mapped[int]
    target_assignment_id: Mapped[int]
    requester_id: Mapped[int]
    target_id: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
