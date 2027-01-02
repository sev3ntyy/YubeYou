"""Плейлисты, «Смотреть позже» и история просмотров."""
from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin


class Playlist(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Плейлист пользователя; системный плейлист = «Смотреть позже»."""

    __tablename__ = "playlists"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        UniqueConstraint("owner_key", "name", name="uq_playlist_owner_name"),
    )


class PlaylistItem(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Видео внутри плейлиста с порядковым номером."""

    __tablename__ = "playlist_items"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    playlist_id: Mapped[str] = mapped_column(ForeignKey("playlists.id", ondelete="CASCADE"), nullable=False, index=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("playlist_id", "video_id", name="uq_playlist_item"),
        Index("ix_playlist_items_order", "playlist_id", "is_deleted", "position"),
    )


class WatchHistory(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Позиция воспроизведения и порядок просмотра («Продолжить просмотр»)."""

    __tablename__ = "watch_history"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    position_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("owner_key", "video_id", name="uq_watch_history_owner_video"),
        Index("ix_watch_history_owner_updated", "owner_key", "is_deleted", "updated_at"),
    )
