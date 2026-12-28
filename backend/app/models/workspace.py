from datetime import time

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str]
    timezone: Mapped[str] = mapped_column(server_default="Asia/Ho_Chi_Minh")
    opens_at: Mapped[time]
    closes_at: Mapped[time]
