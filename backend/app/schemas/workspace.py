from datetime import time
from typing import Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    timezone: str = "Asia/Ho_Chi_Minh"
    opens_at: time
    closes_at: time

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Invalid timezone") from exc
        return value


class WorkspaceOut(WorkspaceCreate):
    id: int


class TemplateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1, max_length=200)
    start_time: time
    end_time: time
    required_staff: int = Field(gt=0, le=2147483647)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        if self.start_time == self.end_time:
            raise ValueError("Shift cannot have zero duration")
        return self


class TemplateOut(TemplateInput):
    id: int
    workspace_id: int
