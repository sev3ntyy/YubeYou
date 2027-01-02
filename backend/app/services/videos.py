"""Сервис видео: загрузка, статус обработки, лента, автодополнение."""
from decimal import Decimal

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.deps import Owner
from app.core.errors import AppError
from app.models.video import Video
from app.repositories.channels import ChannelRepository
from app.repositories.state import StateRepository
from app.repositories.videos import VideoRepository
from app.schemas.common import CursorPage
from app.schemas.video import VideoCreateIn, VideoOut, VideoUpdateIn
from app.services.seed_data import load_seed
from app.services.storage import get_storage
from app.services.video_processor import get_processor


def to_out(video: Video) -> VideoOut:
    """Преобразует ORM-объект в формат карточки SPA."""
    return VideoOut(
        id=video.id, channel_id=video.channel_id, title=video.title,
        description=video.description, category=video.category, tags=video.tags,
        status=video.status, visibility=video.visibility, duration=video.duration_sec,
        views=video.views_count, likes=video.likes_count, dislikes=video.dislikes_count,
        comments_count=video.comments_count, original_url=video.original_url,
        hls_url=video.hls_url, thumbnail_url=video.thumbnail_url,
        palette=video.palette or ["#8B5CF6", "#D946EF"], motif=video.motif,
        badge=video.badge, is_short=video.is_short, monetized=video.monetized,
        ad_slots=video.ad_slots or [], created_at=video.created_at,
    )


async def my_channel_id(db: AsyncSession, owner: Owner) -> str:
    """Возвращает канал владельца: у авторизованного — из БД, у гостя — из настроек."""
    if owner.user_id:
        channel = await ChannelRepository(db).get_by_owner(owner.user_id)
        if channel:
            return channel.id
    state, _ = await StateRepository(db).snapshot(owner.key, load_seed()["state"], load_seed()["analytics"])
    return state["myChannel"]["id"]


async def upload_video(db: AsyncSession, owner: Owner, file: UploadFile, data: VideoCreateIn) -> Video:
    """Сохраняет файл на диск, создаёт запись со статусом обработки."""
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise AppError(f"Файл слишком большой (макс. {settings.max_upload_mb} МБ)", 413, "file_too_large")
    if not content:
        raise AppError("Файл пустой", 400, "empty_file")

    storage = get_storage()
    url = await storage.save(file.filename or "video.mp4", content)
    processed = await get_processor().process(storage.resolve(url), url)
    channel_id = await my_channel_id(db, owner)
    repo = VideoRepository(db)
    video = await repo.create(
        channel_id=channel_id,
        owner_key=owner.key,
        title=data.title,
        description=data.description,
        category=data.category,
        tags=[data.category, "свой канал"],
        status=processed.status,
        visibility=data.visibility,
        duration_sec=processed.duration_sec,
        original_url=processed.playback_url,
        hls_url=processed.hls_url,
        palette=["#8B5CF6", "#D946EF"],
        motif="grid",
        badge="НОВОЕ",
        is_short=data.is_short,
        monetized=True,
        ad_slots=["preroll", "midroll", "postroll"],
        rpm=Decimal("120.00"),
    )
    await db.commit()
    return video


async def create_metadata_video(db: AsyncSession, owner: Owner, payload: dict) -> Video:
    """Создаёт демо-видео без файла (используется compatibility-слоем SPA)."""
    channel_id = await my_channel_id(db, owner)
    video = await VideoRepository(db).create(
        id=payload.get("id"),
        channel_id=channel_id,
        owner_key=owner.key,
        title=payload.get("title", "Без названия"),
        description=payload.get("description", ""),
        category=payload.get("category", "Другое"),
        tags=payload.get("tags", []),
        status="ready",
        visibility="public",
        duration_sec=int(payload.get("duration", 0) or 0),
        original_url=payload.get("videoUrl"),
        palette=payload.get("palette", ["#8B5CF6", "#D946EF"]),
        motif=payload.get("motif", "grid"),
        badge="НОВОЕ",
        is_short=bool(payload.get("isShort")),
        monetized=True,
        ad_slots=["preroll", "midroll", "postroll"],
        rpm=Decimal("120.00"),
    )
    await db.commit()
    return video


async def get_video(db: AsyncSession, video_id: str) -> Video:
    """Возвращает видео или 404."""
    video = await VideoRepository(db).get_visible(video_id)
    if not video:
        raise AppError("Видео не найдено", 404, "video_not_found")
    return video


async def feed(db: AsyncSession, *, cursor: str | None = None, limit: int = 24,
               category: str | None = None, q: str | None = None,
               channel_id: str | None = None, is_short: bool | None = None) -> CursorPage[VideoOut]:
    """Отдаёт страницу ленты с курсором."""
    limit = max(1, min(limit, 60))
    rows, next_cursor = await VideoRepository(db).feed(
        cursor=cursor, limit=limit, category=category, q=q,
        channel_id=channel_id, is_short=is_short,
    )
    return CursorPage[VideoOut](
        items=[to_out(r) for r in rows],
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )


async def suggestions(db: AsyncSession, q: str) -> list[str]:
    """Подсказки поиска по названиям видео."""
    return await VideoRepository(db).suggestions(q)


async def update_video(db: AsyncSession, owner: Owner, video_id: str, data: VideoUpdateIn) -> Video:
    """Редактирует видео только владелец канала."""
    video = await get_video(db, video_id)
    if video.owner_key != owner.key and video.channel_id != await my_channel_id(db, owner):
        raise AppError("Редактировать видео может только владелец", 403, "forbidden")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(video, field, value)
    await db.commit()
    return video


async def delete_video(db: AsyncSession, owner: Owner, video_id: str) -> None:
    """Мягко удаляет видео владельца."""
    video = await get_video(db, video_id)
    if video.owner_key != owner.key and video.channel_id != await my_channel_id(db, owner):
        raise AppError("Удалить видео может только владелец", 403, "forbidden")
    await VideoRepository(db).soft_delete(video)
    await db.commit()


def bootstrap_video_dict(video: Video) -> dict:
    """Одна карточка в формате /api/bootstrap (camelCase для SPA)."""
    d = to_out(video).model_dump()
    d.update({
        "channelId": video.channel_id,
        "createdAt": video.created_at.isoformat(),
        "videoUrl": video.original_url,
        "adSlots": video.ad_slots or [],
        "owner": video.owner_key if video.owner_key and video.owner_key.startswith("guest:") else None,
    })
    return d


def bootstrap_channel_dict(channel) -> dict:
    """Канал в формате /api/bootstrap."""
    return {
        "id": channel.id, "name": channel.name, "handle": channel.handle,
        "subscribers": channel.subscribers_count, "color": channel.color,
        "verified": channel.verified, "category": channel.category,
        "description": channel.description,
    }


def bootstrap_comment_dict(comment) -> dict:
    """Комментарий в формате /api/bootstrap."""
    return {
        "id": comment.id, "videoId": comment.video_id, "author": comment.author,
        "color": comment.color, "text": comment.body, "likes": comment.likes_count,
        "createdAt": "только что" if not comment.created_at else comment.created_at.isoformat(),
        "parentId": comment.parent_id,
    }
