"""Сервис соцфункций: реакции, подписки, вложенные комментарии, плейлисты."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Owner
from app.core.errors import AppError
from app.repositories.channels import ChannelRepository, SubscriptionRepository
from app.repositories.comments import CommentReactionRepository, CommentRepository
from app.repositories.playlists import PlaylistItemRepository, PlaylistRepository, WatchHistoryRepository
from app.repositories.state import StateRepository
from app.repositories.videos import VideoReactionRepository, VideoRepository
from app.schemas.social import CommentIn
from app.services.seed_data import load_seed
from app.services.videos import bootstrap_comment_dict, get_video, my_channel_id


async def _state(db: AsyncSession, owner: Owner) -> tuple[dict, dict]:
    """Достаёт снимок UI-состояния для совместимости с текущим SPA."""
    seed = load_seed()
    return await StateRepository(db).snapshot(owner.key, seed["state"], seed["analytics"])


async def set_reaction(db: AsyncSession, owner: Owner, video_id: str, value: str | None) -> dict:
    """Ставит/снимает лайк или дизлайк, пересчитывая счётчики видео."""
    await get_video(db, video_id)
    repo = VideoReactionRepository(db)
    old = await repo.get_pair(owner.key, video_id)
    old_value = old.value if old and not old.is_deleted else None
    if old_value == value:
        value = None

    if old:
        if value is None:
            await repo.soft_delete(old)
        else:
            old.value = value
            old.is_deleted = False
            old.deleted_at = None
    elif value:
        from app.db.base import new_id
        from app.models.video import VideoReaction
        db.add(VideoReaction(id=new_id("vr_"), owner_key=owner.key, video_id=video_id, value=value))

    likes_delta = int(value == "like") - int(old_value == "like")
    dislikes_delta = int(value == "dislike") - int(old_value == "dislike")
    await VideoRepository(db).increment(video_id, likes_count=likes_delta, dislikes_count=dislikes_delta)

    state, _ = await _state(db, owner)
    state["likedVideos"] = [x for x in state["likedVideos"] if x != video_id]
    state["dislikedVideos"] = [x for x in state["dislikedVideos"] if x != video_id]
    if value == "like":
        state["likedVideos"].append(video_id)
    elif value == "dislike":
        state["dislikedVideos"].append(video_id)
    await StateRepository(db).save(owner.key, state=state)
    await db.commit()

    video = await get_video(db, video_id)
    return {"likes": video.likes_count, "dislikes": video.dislikes_count, "value": value}


async def set_subscribe(db: AsyncSession, owner: Owner, channel_id: str, subscribe: bool) -> dict:
    """Подписка/отписка; счётчик канала обновляется атомарно."""
    channels = ChannelRepository(db)
    channel = await channels.get(channel_id)
    if not channel:
        raise AppError("Канал не найден", 404, "channel_not_found")

    state, _ = await _state(db, owner)
    was = channel_id in state["subscriptions"]
    if subscribe == was:
        return {"subscribers": channel.subscribers_count, "subscribed": subscribe}

    if owner.user_id:
        subs = SubscriptionRepository(db)
        row = await subs.get_pair(owner.user_id, channel_id)
        if subscribe:
            from app.db.base import new_id
            from app.models.channel import Subscription
            if row:
                row.is_deleted = False
                row.deleted_at = None
            else:
                db.add(Subscription(id=new_id("sub_"), subscriber_id=owner.user_id, channel_id=channel_id))
        elif row:
            await subs.soft_delete(row)

    await channels.add_subscribers(channel_id, 1 if subscribe else -1)
    if subscribe:
        state["subscriptions"].append(channel_id)
    else:
        state["subscriptions"] = [x for x in state["subscriptions"] if x != channel_id]
    await StateRepository(db).save(owner.key, state=state)
    await db.commit()
    return {"subscribers": channel.subscribers_count, "subscribed": subscribe}


async def add_comment(db: AsyncSession, owner: Owner, video_id: str, data: CommentIn) -> dict:
    """Добавляет комментарий или ответ (с проверкой родителя и rate-limit в роутере)."""
    await get_video(db, video_id)
    body = data.body.strip()
    if not body:
        raise AppError("Комментарий пустой", 400, "empty_comment")
    state, _ = await _state(db, owner)
    author = owner.username or state["myChannel"]["name"] or "Вы"
    if data.parent_id:
        parent = await CommentRepository(db).get(data.parent_id)
        if not parent or parent.video_id != video_id:
            raise AppError("Родительский комментарий не найден", 404, "parent_not_found")

    row = await CommentRepository(db).create(
        video_id=video_id, owner_key=owner.key, author=author, body=body, parent_id=data.parent_id,
    )
    await VideoRepository(db).increment(video_id, comments_count=1)
    await db.commit()
    return bootstrap_comment_dict(row)


async def toggle_comment_like(db: AsyncSession, owner: Owner, comment_id: str) -> dict:
    """Ставит/снимает лайк комментарию."""
    repo = CommentReactionRepository(db)
    row = await repo.get_pair(comment_id, owner.key)
    state, _ = await _state(db, owner)
    if row and not row.is_deleted:
        await repo.soft_delete(row)
        await CommentRepository(db).increment_likes(comment_id, -1)
        state["commentLikes"] = [x for x in state["commentLikes"] if x != comment_id]
    else:
        from app.db.base import new_id
        from app.models.comment import CommentReaction
        if row:
            row.is_deleted = False
            row.deleted_at = None
        else:
            db.add(CommentReaction(id=new_id("cr_"), comment_id=comment_id, owner_key=owner.key))
        await CommentRepository(db).increment_likes(comment_id, 1)
        state["commentLikes"].append(comment_id)
    await StateRepository(db).save(owner.key, state=state)
    await db.commit()
    comment = await CommentRepository(db).get(comment_id)
    return {"likes": comment.likes_count if comment else 0}


async def set_watch_later(db: AsyncSession, owner: Owner, video_id: str, save: bool) -> None:
    """Добавляет/убирает видео в «Смотреть позже» (системный плейлист)."""
    await get_video(db, video_id)
    state, _ = await _state(db, owner)
    if save and video_id not in state["watchLater"]:
        state["watchLater"].append(video_id)
    elif not save:
        state["watchLater"] = [x for x in state["watchLater"] if x != video_id]
    await StateRepository(db).save(owner.key, state=state)

    playlists = PlaylistRepository(db)
    pl = await playlists.get_system(owner.key, "Смотреть позже")
    if not pl:
        pl = await playlists.create(owner_key=owner.key, name="Смотреть позже", is_system=True)
    items = PlaylistItemRepository(db)
    item = await items.get_pair(pl.id, video_id)
    if save:
        if item:
            item.is_deleted = False
            item.deleted_at = None
        else:
            await items.create(playlist_id=pl.id, video_id=video_id, position=len(state["watchLater"]))
    elif item:
        await items.soft_delete(item)
    await db.commit()


async def add_history(db: AsyncSession, owner: Owner, video_id: str, position_sec: int = 0) -> None:
    """Обновляет историю просмотров и сохранённую позицию."""
    await get_video(db, video_id)
    state, _ = await _state(db, owner)
    state["history"] = [video_id] + [x for x in state["history"] if x != video_id]
    state["history"] = state["history"][:100]
    await StateRepository(db).save(owner.key, state=state)

    history = WatchHistoryRepository(db)
    row = await history.get_pair(owner.key, video_id)
    if row:
        row.position_sec = position_sec
        row.is_deleted = False
        row.deleted_at = None
    else:
        await history.create(owner_key=owner.key, video_id=video_id, position_sec=position_sec)
    await db.commit()


async def clear_history(db: AsyncSession, owner: Owner) -> None:
    """Очищает историю (мягкое удаление)."""
    state, _ = await _state(db, owner)
    state["history"] = []
    await StateRepository(db).save(owner.key, state=state)
    for row in await WatchHistoryRepository(db).recent(owner.key, 500):
        await WatchHistoryRepository(db).soft_delete(row)
    await db.commit()


async def channel_info(db: AsyncSession, owner: Owner, channel_id: str) -> dict:
    """Страница канала + флаг подписки текущего зрителя."""
    channel = await ChannelRepository(db).get(channel_id)
    if not channel:
        raise AppError("Канал не найден", 404, "channel_not_found")
    state, _ = await _state(db, owner)
    return {
        **bootstrap_channel(channel),
        "subscribed": channel_id in state["subscriptions"],
        "isOwner": channel_id == await my_channel_id(db, owner),
    }


def bootstrap_channel(channel) -> dict:
    return {
        "id": channel.id, "name": channel.name, "handle": channel.handle,
        "subscribers": channel.subscribers_count, "color": channel.color,
        "verified": channel.verified, "category": channel.category,
        "description": channel.description,
    }
