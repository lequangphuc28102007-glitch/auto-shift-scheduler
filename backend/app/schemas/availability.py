from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

Hours = Annotated[Decimal, Field(ge=0, le=168, decimal_places=2)]


class AvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    employee_name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    target_hours: Hours
    max_hours: Hours
    slots: dict[str, Literal["free", "preferred", "busy_hard"]] = Field(min_length=1)
    edit_code: SecretStr | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def check_hours(self) -> Self:
        if self.target_hours > self.max_hours:
            raise ValueError("Target hours exceed maximum")
        return self


class AvailabilityReceipt(BaseModel):
    id: int
    edit_code: str | None = None
