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
