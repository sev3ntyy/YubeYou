"""Пользователи и refresh-токены."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin, utcnow


class User(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Аккаунт: email/логин, bcrypt-хеш пароля, собственный канал."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("username", name="uq_users_username"),
    )

    channels: Mapped[list["Channel"]] = relationship(back_populates="owner")
    tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="user")


class RefreshToken(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Храним только хеш refresh-токена; при обновлении делаем ротацию."""

    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="tokens")
