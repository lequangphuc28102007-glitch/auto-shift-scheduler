from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SolverJob(Base):
    __tablename__ = "solver_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "schedule_id"], ["schedules.workspace_id", "schedules.id"]
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="job_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int]
    schedule_id: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="queued")
    solver_status: Mapped[str | None]
    warnings: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
