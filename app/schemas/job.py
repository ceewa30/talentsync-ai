from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    company: str | None = Field(
        default=None,
        max_length=255,
    )

    location: str | None = Field(
        default=None,
        max_length=255,
    )

    description: str = Field(
        min_length=20,
        max_length=50_000,
    )


class JobResponse(BaseModel):
    id: UUID
    title: str
    company: str | None
    location: str | None
    description: str
    parsed_data: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
