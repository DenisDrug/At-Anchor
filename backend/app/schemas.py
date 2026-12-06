from datetime import date as date_type
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class NoteIn(BaseModel):
    client_id: str = Field(min_length=1, max_length=64)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(default="", max_length=5)
    location: str = ""
    tackle: str = ""
    bait: str = ""
    groundbait: str = ""
    description: str = ""
    fish: str = Field(default="", max_length=200)
    fish_count: int = Field(default=0, ge=0, le=9999)
    length_cm: float = Field(default=0.0, ge=0, le=10_000)
    weight_kg: float = Field(default=0.0, ge=0, le=100_000)
    photo: str = ""
    video: str = ""
    weather: dict[str, Any] | None = None
    deleted: bool = False

    @field_validator("date")
    @classmethod
    def _validate_date(cls, value: str) -> str:
        try:
            date_type.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("date must be a valid YYYY-MM-DD date") from exc
        return value


class NoteOut(NoteIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class SyncRequest(BaseModel):
    notes: list[NoteIn] = Field(default_factory=list, max_length=500)


class SyncResponse(BaseModel):
    accepted: list[str]
    notes: list[NoteOut]


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AuthOut(BaseModel):
    token: str
    name: str
    email: str


class UserOut(BaseModel):
    name: str
    email: str
