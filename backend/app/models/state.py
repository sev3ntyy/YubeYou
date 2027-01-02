"""Состояние интерфейса гостя/пользователя и аналитика Студии.

В нормализованных таблицах хранятся все доменные сущности, а здесь —
лёгкий JSON-снимок настроек SPA (тема, мой канал, RPM, события графиков),
чтобы существующий фронтенд работал с новым FastAPI-бэкендом без переписывания.
"""
from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin


class ClientState(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Снимок UI-состояния по ключу владельца (user:<id> или guest:<cookie>)."""

    __tablename__ = "client_states"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    state: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    analytics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
