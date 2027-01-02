"""Схемы видео, загрузки и курсорной ленты."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMSchema


class VideoOut(ORMSchema):
    """Карточка/страница видео в формате, понятном SPA."""

    id: str
    channel_id: str
    title: str
    description: str
    category: str
    tags: list[Any]
    status: str
    visibility: str
    duration: int
    views: int
    likes: int
    dislikes: int
    comments_count: int
    original_url: str | None = None
    hls_url: str | None = None
    thumbnail_url: str | None = None
    palette: list[Any]
    motif: str
    badge: str | None = None
    is_short: bool
    monetized: bool
    ad_slots: list[Any]
    created_at: datetime


class VideoCreateIn(BaseModel):
    """Метаданные при загрузке файла."""

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10000)
    category: str = Field(default="Другое", max_length=64)
    is_short: bool = False
    visibility: str = Field(default="public", pattern="^(public|unlisted|private)$")


class VideoUpdateIn(BaseModel):
    """Редактирование видео создателем."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=64)
    visibility: str | None = Field(default=None, pattern="^(public|unlisted|private)$")


class ReactionOut(BaseModel):
    """Актуальные счётчики лайков/дизлайков."""

    likes: int
    dislikes: int
    value: str | None = None
