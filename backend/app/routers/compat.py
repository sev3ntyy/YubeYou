"""Совместимость с текущим SPA: /api/bootstrap, /api/action, /api/upload.

Все действия делегируют сервисам новой слоистой архитектуры; SPA не нужно
переписывать, пока не будет готов отдельный React-фронтенд.
"""
from typing import Any

from fastapi import APIRouter, File, Request, Response, UploadFile
from sqlalchemy import select

from app.core.deps import DbSession, OwnerDep
from app.core.errors import AppError
from app.core.ratelimit import UploadRateLimit, check_rate_limit
from app.core.security import clear_auth_cookies, set_auth_cookies
from app.models.channel import Channel
from app.models.comment import Comment
from app.models.video import Video
from app.repositories.channels import ChannelRepository, SubscriptionRepository
from app.repositories.comments import CommentReactionRepository
from app.repositories.playlists import PlaylistItemRepository, PlaylistRepository
from app.repositories.state import StateRepository
from app.repositories.videos import VideoReactionRepository
from app.schemas.social import CommentIn
from app.services import analytics as analytics_service
from app.services import auth as auth_service
from app.services import social as social_service
from app.services import videos as video_service
from app.services.seed_data import ensure_seeded, load_seed

router = APIRouter()


def _merge_unique(base: list[str], extra: list[str]) -> list[str]:
    """Объединяет списки, сохраняя порядок без дублей."""
    out = list(base)
    for item in extra:
        if item not in out:
            out.append(item)
    return out


@router.get("/api/bootstrap")
async def bootstrap(db: DbSession, owner: OwnerDep):
    """Полный снимок каталога и состояния для загрузки SPA."""
    await ensure_seeded(db)
    seed = load_seed()
    state, analytics = await StateRepository(db).snapshot(owner.key, seed["state"], seed["analytics"])

    # Синхронизируем списки из нормализованных таблиц с UI-состоянием
    vr = VideoReactionRepository(db)
    state["likedVideos"] = _merge_unique(state.get("likedVideos", []), await vr.liked_ids(owner.key))
    state["dislikedVideos"] = _merge_unique(state.get("dislikedVideos", []), await vr.disliked_ids(owner.key))
    state["commentLikes"] = _merge_unique(state.get("commentLikes", []),
                                          await CommentReactionRepository(db).liked_ids(owner.key))
    if owner.user_id:
        state["subscriptions"] = _merge_unique(state.get("subscriptions", []),
                                               await SubscriptionRepository(db).subscribed_ids(owner.user_id))
    wl = await PlaylistRepository(db).get_system(owner.key, "Смотреть позже")
    if wl:
        wl_ids = [i.video_id for i in await PlaylistItemRepository(db).for_playlist(wl.id)]
        state["watchLater"] = _merge_unique(state.get("watchLater", []), wl_ids)
    from app.repositories.playlists import WatchHistoryRepository
    recent = [h.video_id for h in await WatchHistoryRepository(db).recent(owner.key, 100)]
    state["history"] = _merge_unique(recent, state.get("history", []))[:100]
    await StateRepository(db).save(owner.key, state=state)

    channels = (await db.execute(select(Channel).where(Channel.is_deleted.is_(False)))).scalars().all()
    videos = (await db.execute(select(Video).where(Video.is_deleted.is_(False)))).scalars().all()
    comments = (await db.execute(select(Comment).where(Comment.is_deleted.is_(False)))).scalars().all()

    user = None
    if owner.user_id:
        ch = await ChannelRepository(db).get_by_owner(owner.user_id)
        user = {"id": owner.user_id, "username": owner.username, "channelId": ch.id if ch else None}

    return {
        "channels": [video_service.bootstrap_channel_dict(c) for c in channels],
        "videos": [video_service.bootstrap_video_dict(v) for v in videos],
        "comments": [video_service.bootstrap_comment_dict(c) for c in comments],
        "state": state,
        "analytics": analytics,
        "user": user,
    }


@router.post("/api/upload")
async def legacy_upload(db: DbSession, owner: OwnerDep,
                        _limit: UploadRateLimit, file: UploadFile = File(...)):
    """Сохраняет файл и отдаёт URL; запись Video создаётся следующим вызовом addVideo."""
    from app.config import settings
    from app.services.storage import get_storage
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise AppError(f"Файл слишком большой (макс. {settings.max_upload_mb} МБ)", 413, "file_too_large")
    if not content:
        raise AppError("Файл пустой", 400, "empty_file")
    url = await get_storage().save(file.filename or "video.mp4", content)
    return {"ok": True, "url": url, "size": len(content), "filename": file.filename}


@router.post("/api/action")
async def legacy_action(request: Request, response: Response, db: DbSession, owner: OwnerDep):
    """Единая точка действийSPA → сервисы."""
    body = await request.json()
    action = body.get("type")
    p: dict[str, Any] = body.get("payload") or {}

    # Защита от флуда комментариями (тот же лимит, что и в REST)
    if action == "addComment":
        check_rate_limit(owner.key, "comment", 20, 60)

    if action == "setLikes":
        liked, disliked = bool(p.get("liked")), bool(p.get("disliked"))
        value = "like" if liked else ("dislike" if disliked else None)
        counts = await social_service.set_reaction(db, owner, str(p["videoId"]), value)
        return {"ok": True, "counts": {"likes": counts["likes"], "dislikes": counts["dislikes"]}}

    if action == "setWatchLater":
        await social_service.set_watch_later(db, owner, str(p["videoId"]), bool(p.get("save")))
        return {"ok": True}

    if action == "addHistory":
        await social_service.add_history(db, owner, str(p["videoId"]))
        return {"ok": True}

    if action == "clearHistory":
        await social_service.clear_history(db, owner)
        return {"ok": True}

    if action == "setSubscribe":
        await social_service.set_subscribe(db, owner, str(p["channelId"]), bool(p.get("subscribe")))
        return {"ok": True}

    if action == "addComment":
        cm = await social_service.add_comment(
            db, owner, str(p["videoId"]), CommentIn(body=str(p.get("text", "")), parent_id=p.get("parentId"))
        )
        return {"ok": True, "comment": cm}

    if action == "likeComment":
        await social_service.toggle_comment_like(db, owner, str(p["commentId"]))
        return {"ok": True}

    if action == "addVideo":
        video = await video_service.create_metadata_video(db, owner, p.get("video") or {})
        return {"ok": True, "video": video_service.bootstrap_video_dict(video)}

    if action == "deleteVideo":
        await video_service.delete_video(db, owner, str(p["videoId"]))
        return {"ok": True}

    if action == "recordView":
        await analytics_service.record_view(db, owner, str(p["videoId"]))
        return {"ok": True}

    if action == "recordAd":
        res = await analytics_service.record_ad(
            db, owner, p.get("videoId"), float(p.get("revenue", 0)), str(p.get("slot", "preroll"))
        )
        return {"ok": True, "adRevenue": res["adRevenue"]}

    if action == "setSettings":
        await analytics_service.update_settings(db, owner, p.get("settings") or {})
        return {"ok": True}

    if action == "updateChannel":
        ch = await analytics_service.update_channel(db, owner, p.get("channel") or {})
        return {"ok": True, "channel": ch}

    if action == "register":
        username = str(p.get("username", "")).strip()
        user, access, refresh = await auth_service.register(
            db, email=f"{username.lower()}@yubeyou.net", username=username,
            password=str(p.get("password", "")),
        )
        set_auth_cookies(response, access, refresh)
        ch = await ChannelRepository(db).get_by_owner(user.id)
        return {"ok": True, "user": {"id": user.id, "username": user.username, "channelId": ch.id if ch else None}}

    if action == "login":
        user, access, refresh = await auth_service.login(
            db, login=str(p.get("username", "")).strip(), password=str(p.get("password", ""))
        )
        set_auth_cookies(response, access, refresh)
        ch = await ChannelRepository(db).get_by_owner(user.id)
        return {"ok": True, "user": {"id": user.id, "username": user.username, "channelId": ch.id if ch else None}}

    if action == "logout":
        await auth_service.logout(db, request.cookies.get("yy_refresh"))
        clear_auth_cookies(response)
        return {"ok": True, "user": None}

    if action == "resetSeed":
        raise AppError("Сброс демо-данных доступен только через удаление файла БД", 400, "reset_disabled")

    raise AppError("Неизвестное действие: " + str(action), 400, "unknown_action")
