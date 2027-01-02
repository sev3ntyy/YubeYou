"""Сервис аналитики: просмотры, рекламный доход и показатели Студии."""
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Owner
from app.repositories.state import StateRepository
from app.repositories.videos import AdEventRepository, VideoRepository, VideoViewRepository
from app.services.social import _state


async def record_view(db: AsyncSession, owner: Owner, video_id: str,
                      watch_sec: int = 0, ip_hash: str | None = None) -> dict:
    """Записывает просмотр, обновляет счётчики и статистику Студии."""
    video = await VideoRepository(db).get_visible(video_id)
    if not video:
        return {"ok": False}
    await VideoRepository(db).increment(video_id, views_count=1)
    await VideoViewRepository(db).create(
        video_id=video_id, owner_key=owner.key, ip_hash=ip_hash, watch_sec=watch_sec
    )
    state, analytics = await _state(db, owner)
    analytics["watchMinutes"] = float(analytics.get("watchMinutes", 0)) + video.duration_sec / 60.0
    _append_event(analytics, {"type": "view", "videoId": video_id})
    await StateRepository(db).save(owner.key, analytics=analytics)
    await db.commit()
    return {"views": video.views_count + 1}


async def record_ad(db: AsyncSession, owner: Owner, video_id: str | None,
                    revenue: float, slot: str = "preroll") -> dict:
    """Фиксирует показ рекламы и начисляет доход в Студию (симуляция RPM)."""
    rev = Decimal(str(max(0.0, min(float(revenue), 100.0))))
    await AdEventRepository(db).create(
        video_id=video_id, owner_key=owner.key, slot=slot, revenue_rub=rev
    )
    _, analytics = await _state(db, owner)
    analytics["impressions"] = int(analytics.get("impressions", 0)) + 1
    analytics["adRevenue"] = float(analytics.get("adRevenue", 0)) + float(rev)
    _append_event(analytics, {"type": "ad", "videoId": video_id, "revenue": float(rev), "slot": slot})
    await StateRepository(db).save(owner.key, analytics=analytics)
    await db.commit()
    return {"adRevenue": analytics["adRevenue"], "impressions": analytics["impressions"]}


async def studio(db: AsyncSession, owner: Owner) -> dict[str, Any]:
    """Сводка Студии создателя: KPI, график дохода, настройки монетизации."""
    state, analytics = await _state(db, owner)
    total_revenue = await AdEventRepository(db).total_revenue(owner.key)
    daily = await AdEventRepository(db).daily_revenue()
    return {
        "adRevenue": float(total_revenue) if owner.user_id else float(analytics.get("adRevenue", 0)),
        "impressions": int(analytics.get("impressions", 0)),
        "views": await VideoRepository(db).total_views(owner.key),
        "watchMinutes": float(analytics.get("watchMinutes", 0)),
        "subscribers": state["myChannel"]["subscribers"],
        "events": analytics.get("events", [])[-400:],
        "dailyRevenue": [{"date": d, "value": float(v)} for d, v in daily],
        "settings": state["settings"],
        "myChannel": state["myChannel"],
    }


async def update_settings(db: AsyncSession, owner: Owner, patch: dict) -> dict:
    """Обновляет настройки рекламы и RPM в снимке состояния."""
    state, _ = await _state(db, owner)
    state["settings"].update(patch or {})
    await StateRepository(db).save(owner.key, state=state)
    await db.commit()
    return state["settings"]


async def update_channel(db: AsyncSession, owner: Owner, patch: dict) -> dict:
    """Обновляет данные «Моего канала» и синхронизирует таблицу channels."""
    state, _ = await _state(db, owner)
    state["myChannel"].update(patch or {})
    ch = state["myChannel"]
    from app.repositories.channels import ChannelRepository
    row = await ChannelRepository(db).get(ch["id"])
    if row:
        row.name = ch.get("name", row.name)
        row.handle = ch.get("handle", row.handle)
        row.description = ch.get("description", row.description)
        row.color = ch.get("color", row.color)
    await StateRepository(db).save(owner.key, state=state)
    await db.commit()
    return ch


def _append_event(analytics: dict, event: dict) -> None:
    """Ограничиваем ленту событий 400 записями."""
    import datetime
    event.setdefault("ts", datetime.datetime.now(datetime.timezone.utc).isoformat())
    analytics.setdefault("events", []).append(event)
    analytics["events"] = analytics["events"][-400:]
