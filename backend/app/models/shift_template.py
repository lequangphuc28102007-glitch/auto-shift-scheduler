from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ShiftTemplate(Base):
    __tablename__ = "shift_templates"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint("required_staff > 0", name="positive_staff"),
        CheckConstraint("start_time <> end_time", name="nonempty_shift"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"))
    name: Mapped[str]
    start_time: Mapped[time]
    end_time: Mapped[time]
    required_staff: Mapped[int]
    is_active: Mapped[bool] = mapped_column(server_default=true())
