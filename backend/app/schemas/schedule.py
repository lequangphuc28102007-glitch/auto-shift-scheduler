from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspace_id: int = Field(gt=0, le=2147483647)
    week_start_date: date
    deadline_at: datetime


class ScheduleOut(ScheduleCreate):
    id: int
    share_token: str
    status: str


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
