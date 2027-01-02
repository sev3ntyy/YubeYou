"""Видео, реакции, просмотры и события рекламы."""
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin


class Video(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Видео: статус обработки, счётчики, URL оригинала и HLS, метаданные."""

    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), nullable=False)
    owner_key: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="Другое", nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ready", nullable=False)
    visibility: Mapped[str] = mapped_column(String(24), default="public", nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    views_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dislikes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    original_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    hls_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    palette: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    motif: Mapped[str] = mapped_column(String(32), default="grid", nullable=False)
    badge: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_short: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    monetized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ad_slots: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    rpm: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("120.00"), nullable=False)

    # Составной индекс для курсорной пагинации ленты (created_at, id)
    __table_args__ = (
        Index("ix_videos_feed_cursor", "status", "visibility", "is_deleted", "created_at", "id"),
        Index("ix_videos_channel_feed", "channel_id", "is_deleted", "created_at", "id"),
        Index("ix_videos_category_feed", "category", "is_deleted", "created_at", "id"),
        Index("ix_videos_short_feed", "is_short", "is_deleted", "created_at", "id"),
    )

    channel: Mapped["Channel"] = relationship(back_populates="videos")


class VideoReaction(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Лайк/дизлайк пользователя или гостя на видео."""

    __tablename__ = "video_reactions"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    value: Mapped[str] = mapped_column(String(12), nullable=False)  # like | dislike

    __table_args__ = (
        UniqueConstraint("owner_key", "video_id", name="uq_video_reaction_owner"),
    )


class VideoView(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Факт просмотра для аналитики и антифрода."""

    __tablename__ = "video_views"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    watch_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        Index("ix_video_views_video_created", "video_id", "created_at"),
    )


class AdEvent(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Показ рекламы и начисленный доход (симуляция RPM для Студии)."""

    __tablename__ = "ad_events"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    video_id: Mapped[str | None] = mapped_column(ForeignKey("videos.id", ondelete="SET NULL"), nullable=True)
    owner_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    slot: Mapped[str] = mapped_column(String(24), default="preroll", nullable=False)
    revenue_rub: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0"), nullable=False)

    __table_args__ = (
        Index("ix_ad_events_video_created", "video_id", "created_at"),
    )
