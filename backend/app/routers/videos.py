"""Эндпоинты видео: лента с курсором, поиск, загрузка, редактирование."""
from fastapi import APIRouter, File, Form, Query, UploadFile

from app.core.deps import DbSession, OwnerDep
from app.core.ratelimit import UploadRateLimit
from app.schemas.common import CursorPage
from app.schemas.video import VideoCreateIn, VideoOut, VideoUpdateIn
from app.services import videos as video_service

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("", response_model=CursorPage[VideoOut])
async def list_videos(
    db: DbSession,
    cursor: str | None = Query(default=None, description="Курсор следующей страницы"),
    limit: int = Query(default=24, ge=1, le=60),
    category: str | None = None,
    q: str | None = None,
    channel_id: str | None = None,
    is_short: bool | None = None,
):
    """Курсорная лента/каталог с фильтрами."""
    return await video_service.feed(
        db, cursor=cursor, limit=limit, category=category,
        q=q, channel_id=channel_id, is_short=is_short,
    )


@router.get("/suggestions")
async def search_suggestions(db: DbSession, q: str = Query(min_length=1, max_length=100)):
    """Автодополнение поискового поля."""
    return {"items": await video_service.suggestions(db, q)}


@router.post("/upload", response_model=VideoOut, status_code=201)
async def upload_video(
    db: DbSession,
    owner: OwnerDep,
    _limit: UploadRateLimit,
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form("Другое"),
    is_short: bool = Form(False),
    visibility: str = Form("public"),
):
    """Загружает видео с rate-limit и статусом «Обрабатывается…» → «Готово»."""
    data = VideoCreateIn(title=title, description=description, category=category,
                         is_short=is_short, visibility=visibility)
    video = await video_service.upload_video(db, owner, file, data)
    return video_service.to_out(video)


@router.get("/{video_id}", response_model=VideoOut)
async def get_video(db: DbSession, video_id: str):
    """Страница видео: метаданные и ссылка на файл/HLS."""
    return video_service.to_out(await video_service.get_video(db, video_id))


@router.patch("/{video_id}", response_model=VideoOut)
async def update_video(db: DbSession, owner: OwnerDep, video_id: str, data: VideoUpdateIn):
    """Редактирует видео (только владелец)."""
    return video_service.to_out(await video_service.update_video(db, owner, video_id, data))


@router.delete("/{video_id}")
async def delete_video(db: DbSession, owner: OwnerDep, video_id: str):
    """Мягко удаляет видео (только владелец)."""
    await video_service.delete_video(db, owner, video_id)
    return {"ok": True}
