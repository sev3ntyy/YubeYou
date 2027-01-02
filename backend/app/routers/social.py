"""Эндпоинты лайков, подписок, каналов, плейлистов и истории."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.deps import DbSession, OwnerDep
from app.repositories.playlists import PlaylistItemRepository, PlaylistRepository
from app.repositories.state import StateRepository
from app.services import social as social_service
from app.services.videos import bootstrap_channel_dict, bootstrap_video_dict, get_video

router = APIRouter(prefix="/api/v1", tags=["social"])


class ReactionIn(BaseModel):
    """like / dislike / null (снять реакцию)."""

    value: str | None = Field(default=None, pattern="^(like|dislike)$")


class SubscribeIn(BaseModel):
    subscribe: bool = True


class WatchLaterIn(BaseModel):
    save: bool = True


class PlaylistIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""


@router.post("/videos/{video_id}/reaction")
async def set_reaction(db: DbSession, owner: OwnerDep, video_id: str, data: ReactionIn):
    """Ставит/снимает лайк или дизлайк."""
    return await social_service.set_reaction(db, owner, video_id, data.value)


@router.post("/channels/{channel_id}/subscribe")
async def subscribe(db: DbSession, owner: OwnerDep, channel_id: str, data: SubscribeIn):
    """Подписывает/отписывает от канала."""
    return await social_service.set_subscribe(db, owner, channel_id, data.subscribe)


@router.get("/channels/{channel_id}")
async def channel_page(db: DbSession, owner: OwnerDep, channel_id: str):
    """Страница канала с флагом подписки."""
    return await social_service.channel_info(db, owner, channel_id)


@router.get("/channels")
async def list_channels(db: DbSession):
    """Список каналов каталога."""
    from sqlalchemy import select
    from app.models.channel import Channel
    rows = (await db.execute(select(Channel).where(Channel.is_deleted.is_(False)))).scalars().all()
    return [bootstrap_channel_dict(r) for r in rows]


@router.post("/videos/{video_id}/watch-later")
async def watch_later(db: DbSession, owner: OwnerDep, video_id: str, data: WatchLaterIn):
    """Добавляет/убирает видео из «Смотреть позже»."""
    await social_service.set_watch_later(db, owner, video_id, data.save)
    return {"ok": True}


@router.get("/playlists")
async def list_playlists(db: DbSession, owner: OwnerDep):
    """Плейлисты текущего владельца с видео внутри."""
    pls = await PlaylistRepository(db).for_owner(owner.key)
    out = []
    for pl in pls:
        items = await PlaylistItemRepository(db).for_playlist(pl.id)
        videos = []
        for item in items:
            v = await get_video(db, item.video_id)
            videos.append(bootstrap_video_dict(v))
        out.append({"id": pl.id, "name": pl.name, "description": pl.description,
                    "is_system": pl.is_system, "videos": videos})
    return out


@router.post("/playlists", status_code=201)
async def create_playlist(db: DbSession, owner: OwnerDep, data: PlaylistIn):
    """Создаёт пользовательский плейлист."""
    pl = await PlaylistRepository(db).create(owner_key=owner.key, name=data.name, description=data.description)
    return {"id": pl.id, "name": pl.name, "description": pl.description, "is_system": pl.is_system}


@router.post("/playlists/{playlist_id}/videos/{video_id}")
async def add_to_playlist(db: DbSession, owner: OwnerDep, playlist_id: str, video_id: str):
    """Добавляет видео в плейлист владельца."""
    pl = await PlaylistRepository(db).get(playlist_id)
    if not pl or pl.owner_key != owner.key:
        from app.core.errors import AppError
        raise AppError("Плейлист не найден", 404, "playlist_not_found")
    await get_video(db, video_id)
    items = PlaylistItemRepository(db)
    if not await items.get_pair(playlist_id, video_id):
        await items.create(playlist_id=playlist_id, video_id=video_id,
                           position=len(await items.for_playlist(playlist_id)))
    await db.commit()
    return {"ok": True}


@router.get("/history")
async def history(db: DbSession, owner: OwnerDep):
    """История просмотров и «Продолжить просмотр»."""
    state, _ = await StateRepository(db).snapshot(owner.key, {}, {})
    return {"items": state.get("history", [])}


@router.delete("/history")
async def clear_history(db: DbSession, owner: OwnerDep):
    """Очищает историю."""
    await social_service.clear_history(db, owner)
    return {"ok": True}
