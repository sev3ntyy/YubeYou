"""Эндпоинты просмотров, рекламы и Студии создателя."""
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.deps import DbSession, OwnerDep
from app.services import analytics as analytics_service
from app.services import social as social_service

router = APIRouter(prefix="/api/v1", tags=["analytics"])


class ViewIn(BaseModel):
    watch_sec: int = Field(default=0, ge=0)


class AdIn(BaseModel):
    video_id: str | None = None
    revenue: float = Field(default=0.0, ge=0, le=100)
    slot: str = Field(default="preroll", pattern="^(preroll|midroll|postroll)$")


class SettingsIn(BaseModel):
    settings: dict = Field(default_factory=dict)


class ChannelIn(BaseModel):
    channel: dict = Field(default_factory=dict)


def _ip_hash(request: Request) -> str:
    """Хеш IP для антифрода (сырой IP в БД не пишем)."""
    import hashlib
    ip = request.client.host if request.client else "unknown"
    return hashlib.sha256(ip.encode("utf-8")).hexdigest()[:32]


@router.post("/videos/{video_id}/view")
async def record_view(db: DbSession, owner: OwnerDep, request: Request, video_id: str, data: ViewIn):
    """Учитывает просмотр для счётчика и аналитики."""
    return await analytics_service.record_view(db, owner, video_id, data.watch_sec, _ip_hash(request))


@router.post("/ads")
async def record_ad(db: DbSession, owner: OwnerDep, data: AdIn):
    """Фиксирует рекламный показ и доход (симуляция монетизации)."""
    return await analytics_service.record_ad(db, owner, data.video_id, data.revenue, data.slot)


@router.get("/studio")
async def studio(db: DbSession, owner: OwnerDep):
    """KPI Студии, график дохода и настройки рекламы."""
    return await analytics_service.studio(db, owner)


@router.patch("/settings")
async def update_settings(db: DbSession, owner: OwnerDep, data: SettingsIn):
    """Сохраняет настройки RPM и рекламных слотов."""
    return await analytics_service.update_settings(db, owner, data.settings)


@router.patch("/my-channel")
async def update_channel(db: DbSession, owner: OwnerDep, data: ChannelIn):
    """Обновляет «Мой канал» синхронно в БД и в UI-состоянии."""
    return await analytics_service.update_channel(db, owner, data.channel)
