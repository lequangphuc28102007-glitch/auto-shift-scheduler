from datetime import date, datetime
from secrets import token_urlsafe

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Schedule(Base):
    __tablename__ = "schedules"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        UniqueConstraint("workspace_id", "week_start_date"),
        CheckConstraint(
            "status IN ('collecting', 'processing', 'draft', 'published')",
            name="schedule_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"))
    week_start_date: Mapped[date]
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    share_token: Mapped[str] = mapped_column(unique=True, default=token_urlsafe)
    status: Mapped[str] = mapped_column(server_default="collecting")
