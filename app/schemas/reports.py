from datetime import date, datetime, timedelta
from typing import Annotated, Literal, get_args
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]
Category = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
Location = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]
Kind = Literal["lost", "found"]
Status = Literal["open", "resolved"]
KINDS = frozenset(get_args(Kind))
STATUSES = frozenset(get_args(Status))

# A fixed floor catches year typos (0202, 1026) and never goes stale in tests.
EARLIEST_EVENT_DATE = date(2020, 1, 1)


def latest_event_date() -> date:
    # One day of slack: users east of UTC (e.g. Egypt, UTC+2) reach "tomorrow"
    # before the UTC server does.
    return date.today() + timedelta(days=1)


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    description: Description
    kind: Kind
    category: Category
    location: Location
    event_date: date

    @field_validator("title", "description", "category", "location")
    @classmethod
    def reject_nul(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("NUL is not permitted")
        return value

    @field_validator("event_date", mode="before")
    @classmethod
    def iso_date_only(cls, value):
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("event_date must be an ISO date")
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("event_date must be an ISO date") from None
        if parsed.isoformat() != value:
            raise ValueError("event_date must be an ISO date")
        if not EARLIEST_EVENT_DATE <= parsed <= latest_event_date():
            raise ValueError("event_date is outside the accepted range")
        return parsed


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    description: str
    kind: Kind
    category: str
    location: str
    event_date: date
    status: Status
    photo_url: str | None = None
    created_at: datetime


class ReportPageResponse(BaseModel):
    items: list[ReportResponse]
    total: int
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
