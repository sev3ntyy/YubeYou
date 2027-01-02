"""Базовый declarative-класс и общие миксины для всех таблиц."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Текущее время в UTC (используется как default во всех таблицах)."""
    return datetime.now(timezone.utc)


def new_id(prefix: str = "") -> str:
    """Генерирует читаемый строковый UUID с префиксом таблицы."""
    return f"{prefix}{uuid4().hex[:16]}"


class Base(DeclarativeBase):
    """Общий предок моделей SQLAlchemy 2.0."""


class TimestampMixin:
    """Стандартные даты создания и обновления."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class SoftDeleteMixin:
    """Мягкое удаление: строка остаётся в БД, но помечается deleted_at."""

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True, index=True
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class IdentifierMixin:
    """Строковый первичный ключ."""

    id: Mapped[str] = mapped_column(String(48), primary_key=True, default=lambda: new_id())
