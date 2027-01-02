"""Эндпоинты комментариев: дерево ответов, создание, лайки."""
from fastapi import APIRouter, Query

from app.core.deps import DbSession, OwnerDep
from app.core.ratelimit import CommentRateLimit
from app.repositories.comments import CommentRepository
from app.schemas.social import CommentIn, CommentOut
from app.services import social as social_service

router = APIRouter(tags=["comments"])


@router.get("/videos/{video_id}/comments", response_model=list[CommentOut])
async def list_comments(db: DbSession, video_id: str, limit: int = Query(default=200, ge=1, le=500)):
    """Возвращает плоский список (вложенность собирается по parent_id на клиенте)."""
    rows = await CommentRepository(db).for_video(video_id, limit=limit)
    return [CommentOut(
        id=r.id, video_id=r.video_id, author=r.author, color=r.color,
        text=r.body, likes=r.likes_count, parent_id=r.parent_id, created_at=r.created_at,
    ) for r in rows]


@router.post("/videos/{video_id}/comments", status_code=201)
async def create_comment(
    db: DbSession, owner: OwnerDep, _limit: CommentRateLimit, video_id: str, data: CommentIn
):
    """Добавляет комментарий или ответ (rate limit: 20 в минуту)."""
    return await social_service.add_comment(db, owner, video_id, data)


@router.post("/comments/{comment_id}/like")
async def like_comment(db: DbSession, owner: OwnerDep, comment_id: str):
    """Переключает лайк комментария."""
    return await social_service.toggle_comment_like(db, owner, comment_id)
