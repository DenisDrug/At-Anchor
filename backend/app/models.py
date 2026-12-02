from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    # client_id приходит с телефона и делает синхронизацию идемпотентной.
    client_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    date: Mapped[str] = mapped_column(String(10), index=True)
    time: Mapped[str] = mapped_column(String(5), default="")
    location: Mapped[str] = mapped_column(Text, default="")
    tackle: Mapped[str] = mapped_column(Text, default="")
    bait: Mapped[str] = mapped_column(Text, default="")
    groundbait: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    fish: Mapped[str] = mapped_column(Text, default="")
    fish_count: Mapped[int] = mapped_column(default=0)
    length_cm: Mapped[float] = mapped_column(default=0.0)
    weight_kg: Mapped[float] = mapped_column(default=0.0)
    photo: Mapped[str] = mapped_column(Text, default="")
    video: Mapped[str] = mapped_column(Text, default="")
    weather: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
