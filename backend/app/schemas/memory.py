from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=16000)
    category: str = Field(min_length=1, max_length=80)
    event_date: date | None = None

    @field_validator("title", "text", "category")
    @classmethod
    def strip_nonempty_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must contain non-whitespace text.")
        return normalized


class MemoryUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=16000)
    category: str = Field(min_length=1, max_length=80)
    event_date: date | None = None

    @field_validator("title", "text", "category")
    @classmethod
    def strip_nonempty_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must contain non-whitespace text.")
        return normalized


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    text: str
    category: str
    event_date: date | None
    created_at: datetime
    updated_at: datetime


class MemoryListResponse(BaseModel):
    memories: list[MemoryResponse]
