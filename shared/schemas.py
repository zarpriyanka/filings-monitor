"""Pydantic models (like DTOs with Bean Validation)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Topic = Literal[
    "enforcement", "rulemaking", "guidance", "reports", "events", "administration", "other"
]
Severity = Literal["low", "medium", "high"]


class ParsedRelease(BaseModel):
    """What the processor must get out of a page before it is saved."""

    release_number: str = Field(pattern=r"^\d{4}-\d+$")
    title: str = Field(min_length=1)
    published_on: date
    url: str = Field(pattern=r"^https://www\.sec\.gov/")
    body: str = Field(min_length=1)
    s3_key: str


class Analysis(BaseModel):
    """What Gemini must return. Anything else is rejected, not saved."""

    model_config = ConfigDict(from_attributes=True)

    summary: str
    companies: list[str]
    topic: Topic
    severity: Severity

    @field_validator("summary")
    @classmethod
    def check_summary(cls, value: str) -> str:
        value = " ".join(value.split())
        if not 1 <= len(value) <= 1000:
            raise ValueError("summary must be 1 to 1000 characters")
        return value


class ReleaseQuery(BaseModel):
    """Query parameters for GET /releases."""

    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(default=None, max_length=200)
    date_from: date | None = None
    date_to: date | None = None
    topic: Topic | None = None
    severity: Severity | None = None
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def check_range(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must not be after date_to")
        return self


class ReleaseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    release_number: str
    title: str
    published_on: date
    url: str
    analysis: Analysis | None


class ReleaseDetail(ReleaseSummary):
    body: str
