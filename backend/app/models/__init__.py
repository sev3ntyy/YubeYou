"""Все модели SQLAlchemy: импорт здесь нужен для Alembic autogenerate."""
from app.db.base import Base
from app.models.channel import Channel, Subscription
from app.models.comment import Comment, CommentReaction
from app.models.playlist import Playlist, PlaylistItem, WatchHistory
from app.models.state import ClientState
from app.models.user import RefreshToken, User
from app.models.video import AdEvent, Video, VideoReaction, VideoView

__all__ = [
    "Base", "User", "RefreshToken", "Channel", "Subscription",
    "Video", "VideoReaction", "VideoView", "AdEvent",
    "Comment", "CommentReaction", "Playlist", "PlaylistItem",
    "WatchHistory", "ClientState",
]
