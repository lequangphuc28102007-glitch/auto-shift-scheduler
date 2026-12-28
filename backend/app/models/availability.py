from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Numeric, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Availability(Base):
    __tablename__ = "availabilities"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "schedule_id"], ["schedules.workspace_id", "schedules.id"]
        ),
        UniqueConstraint("workspace_id", "schedule_id", "id"),
        CheckConstraint(
            "0 <= target_hours AND target_hours <= max_hours", name="hours"
        ),
        CheckConstraint(
            """jsonb_typeof(slots) = 'object' AND
               jsonb_path_query_array(slots, '$.*') <@ '["free","preferred","busy_hard"]'::jsonb""",
            name="slot_states",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int]
    schedule_id: Mapped[int]
    employee_name: Mapped[str]
    edit_code_hash: Mapped[str]
    target_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    max_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    # One submission per employee per week, keyed by YYYY-MM-DD:shift_template_id.
    slots: Mapped[dict[str, str]] = mapped_column(JSONB)
