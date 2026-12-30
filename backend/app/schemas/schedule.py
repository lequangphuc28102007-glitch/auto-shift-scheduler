from datetime import UTC, date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, computed_field

from app.schemas.workspace import TemplateOut, WorkspaceOut


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspace_id: int = Field(gt=0, le=2147483647)
    week_start_date: date
    deadline_at: datetime


class ScheduleOut(ScheduleCreate):
    id: int
    share_token: str
    status: str

    @computed_field
    @property
    def registration_open(self) -> bool:
        return self.status == "collecting" and self.deadline_at > datetime.now(UTC)


class PublicTemplate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    start_time: time
    end_time: time
    required_staff: int


class PublicSchedule(BaseModel):
    workspace_name: str
    timezone: str
    week_start_date: date
    deadline_at: datetime
    shift_templates: list[PublicTemplate]


class JobAccepted(BaseModel):
    job_id: int


class JobOut(BaseModel):
    job_id: int = Field(validation_alias="id")
    schedule_id: int
    status: str
    solver_status: str | None
    warnings: list[dict]
    finished_at: datetime | None


class AssignmentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    availability_id: int | None = Field(default=None, gt=0, le=2147483647)
    is_locked: bool | None = None


class AssignmentOut(BaseModel):
    id: int
    schedule_id: int
    availability_id: int
    shift_template_id: int
    shift_date: date
    is_locked: bool


class EmployeeOut(BaseModel):
    id: int
    employee_name: str
    target_hours: float
    max_hours: float
    slots: dict[str, str]


class SwapSlot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    employee_name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    shift_date: date
    shift_name: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00]+$")


class SwapCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: SwapSlot
    target: SwapSlot
    edit_code: SecretStr = Field(min_length=1, max_length=64)


class SwapDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["approved", "rejected"]


class SwapReceipt(BaseModel):
    id: int
    status: str


class PendingSwap(SwapReceipt):
    assignment_id: int
    target_assignment_id: int
    requester_id: int
    target_id: int


class ScheduleDetail(BaseModel):
    workspace: WorkspaceOut
    schedule: ScheduleOut
    shift_templates: list[TemplateOut]
    employees: list[EmployeeOut]
    assignments: list[AssignmentOut]
    pending_swaps: list[PendingSwap]
    job: JobOut | None
    warnings: list[dict]
