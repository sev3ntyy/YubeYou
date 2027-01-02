"""Схемы каналов, комментариев и плейлистов."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMSchema


class ChannelOut(ORMSchema):
    """Публичная страница канала."""

    id: str
    owner_id: str
    name: str
    handle: str
    description: str
    banner_url: str | None = None
    avatar_url: str | None = None
    color: str
    category: str
    verified: bool
    subscribers: int
    created_at: datetime


class ChannelUpdateIn(BaseModel):
    """Редактирование канала владельцем."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    handle: str | None = Field(default=None, max_length=64)
    banner_url: str | None = None
    avatar_url: str | None = None


class CommentIn(BaseModel):
    """Новый комментарий или ответ на комментарий."""

    body: str = Field(min_length=1, max_length=2000)
    parent_id: str | None = None


class CommentOut(ORMSchema):
    """Комментарий в дереве обсуждения."""

    id: str
    video_id: str
    author: str
    color: str
    text: str
    likes: int
    parent_id: str | None = None
    created_at: datetime


class PlaylistOut(ORMSchema):
    """Плейлист пользователя."""

    id: str
    owner_key: str
    name: str
    description: str
    is_system: bool
    created_at: datetime
