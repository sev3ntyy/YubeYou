"""Каналы и подписки."""
from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin


class Channel(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Канал создателя: баннер, аватар, описание, счётчик подписчиков."""

    __tablename__ = "channels"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    handle: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    banner_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    color: Mapped[str] = mapped_column(String(32), default="#8B5CF6", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="Мой канал", nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subscribers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    owner: Mapped["User"] = relationship(back_populates="channels")
    videos: Mapped[list["Video"]] = relationship(back_populates="channel")


class Subscription(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Подписка пользователя на канал (мягкое удаление = отписка)."""

    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    subscriber_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("subscriber_id", "channel_id", name="uq_subscriptions_pair"),
    )
